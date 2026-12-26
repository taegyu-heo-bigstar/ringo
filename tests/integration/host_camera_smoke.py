"""Exercise authenticated RTSP with a synthetic publisher in a loopback-only stack."""
import argparse
from base64 import b64encode
import re
import socket
import subprocess
from urllib.parse import urljoin, urlsplit

import smoke


def decode_hls(path, ffmpeg):
    def absolute_path(parent, child):
        url = urlsplit(urljoin(smoke.BASE + parent, child))
        assert url.netloc == urlsplit(smoke.BASE).netloc and url.path.startswith("/streams/hls/")
        return url.path + ("?" + url.query if url.query else "")

    def fragment():
        playlist = smoke.request(path).decode()
        variant = next((line for line in playlist.splitlines()
                        if line and not line.startswith("#") and ".m3u8" in line), None)
        media_path = absolute_path(path, variant) if variant else path
        lines = smoke.request(media_path).decode().splitlines()
        segment = next((line for line in lines if line and not line.startswith("#")), None)
        if segment is None:
            return None
        init = next((re.search(r'URI="([^"]+)"', line)[1] for line in lines
                     if line.startswith("#EXT-X-MAP:")), None)
        return ((smoke.request(absolute_path(media_path, init)) if init else b"")
                + smoke.request(absolute_path(media_path, segment)))

    result = subprocess.run([ffmpeg, "-v", "error", "-xerror", "-i", "pipe:0",
                             "-frames:v", "10", "-an", "-f", "null", "-"],
                            input=smoke.wait(fragment, deadline=25), capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr.decode(errors="replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:18080")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    if urlsplit(args.base).hostname not in {"127.0.0.1", "localhost"}:
        parser.error("Run against an isolated loopback Compose stack")
    smoke.BASE = args.base
    request = smoke.request
    smoke.wait(lambda: request("/api/v1/health")["status"] == "ok")
    assert any(device["identifier"] == "testsrc2" for device in request("/api/v1/devices/cameras"))

    def camera(name):
        rows = request("/api/v1/shinigami")
        row = next((item for item in rows if item["name"] == name), None)
        return row or request("/api/v1/shinigami", "POST",
                              {"name": name, "source_type": "host", "width": 320, "height": 240, "fps": 10})

    first, second = camera("host-fixture"), camera("host-other")
    base = f'/api/v1/shinigami/{first["id"]}'
    assert request(base)["source_type"] == "host"
    assert request(base + "/status")["status"] == "OFFLINE"
    credentials = request(base + "/publish-credentials", "POST")
    assert "password" not in request(base) and "secret_hash" not in request(base)

    def publisher(secret, path):
        url = f'rtsp://{credentials["username"]}:{secret}@127.0.0.1:{credentials["port"]}/{path}'
        return [args.ffmpeg, "-v", "error", "-nostdin", "-re", "-f", "lavfi",
                "-i", "testsrc2=size=320x240:rate=10", "-an", "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-preset", "ultrafast", "-g", "10", "-t", "120",
                "-f", "rtsp", "-rtsp_transport", "tcp", url]

    def deny(secret, path):
        response = subprocess.run(publisher(secret, path), capture_output=True, timeout=12)
        assert response.returncode != 0 and b"401 Unauthorized" in response.stderr, \
            "Expected MediaMTX to reject the publisher"

    deny("invalid", first["stream_path"])
    deny(credentials["password"], second["stream_path"])
    assert request(base + "/status")["status"] == "OFFLINE"
    path = request(base + "/endpoints")[0]["url"]

    def stream(secret):
        return subprocess.Popen(publisher(secret, first["stream_path"]), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)

    def status(value):
        smoke.wait(lambda: request(base + "/status")["status"] == value, deadline=25)

    def deny_rtsp_read():
        target = f'rtsp://127.0.0.1:{credentials["port"]}/{first["stream_path"]}'
        authorization = b64encode(f'{credentials["username"]}:{credentials["password"]}'.encode("ascii"))
        with socket.create_connection(("127.0.0.1", credentials["port"]), timeout=5) as connection:
            connection.sendall(f"DESCRIBE {target} RTSP/1.0\r\nCSeq: 1\r\n".encode("ascii")
                               + b"Authorization: Basic " + authorization + b"\r\n\r\n")
            with connection.makefile("rb") as response:
                assert response.readline().split()[:2] == [b"RTSP/1.0", b"401"]

    with stream(credentials["password"]) as process:
        try:
            status("ONLINE")
            deny_rtsp_read()
            decode_hls(path, args.ffmpeg)
            replacement = request(base + "/publish-credentials", "POST")
            assert process.wait(timeout=15) != 0, "Credential rotation did not disconnect the publisher"
        finally:
            if process.poll() is None:
                process.kill()
    status("OFFLINE")
    deny(credentials["password"], first["stream_path"])
    with stream(replacement["password"]) as process:
        try:
            status("ONLINE")
            process.terminate()
        finally:
            if process.poll() is None:
                process.kill()
    status("OFFLINE")
    with stream(replacement["password"]) as process:
        try:
            status("ONLINE")
            request(base + "/disable", "POST")
            status("DISABLED")
            assert process.wait(timeout=15) != 0
        finally:
            if process.poll() is None:
                process.kill()
    deny(replacement["password"], first["stream_path"])
    request(base + "/enable", "POST")
    status("OFFLINE")
    print("Host RTSP publish-only credentials, path isolation, HLS decode, restart and disable passed")


if __name__ == "__main__":
    main()

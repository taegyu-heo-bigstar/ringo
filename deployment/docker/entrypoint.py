"""Wait for the media server before starting the single backend process."""
import http.client
import json
import os
import socket
import sys
import time
import urllib.request

# The script is executed by path; include the application root explicitly.

from snr_server.settings import Settings

INGRESS = "/run/ringo-serve/private/ingress.sock"
API_SOCKET = "/run/ringo-api/api.sock"


class ServeConnection(http.client.HTTPConnection):
    """Use the protected Serve listener. Never assert identity over TCP."""

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(INGRESS)


def gateway_health(settings):
    if settings.local_dev:
        connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=2)
        headers = {}
    else:
        connection = ServeConnection("localhost", timeout=2)
        headers = {"Tailscale-User-Login": settings.owner_login}
    try:
        connection.request("GET", "/api/v1/health", headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            return False
        data = json.load(response)
        return isinstance(data, dict) and data.get("status") == "ok"
    finally:
        connection.close()


def request(url):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as response:
        return json.load(response)

def health():
    # Verify the complete local gateway/API route, including the identity check.
    try:
        settings = Settings.from_env()
        settings.validate()
        if not gateway_health(settings):
            return False
        media = request("http://127.0.0.1:9997/v3/paths/list")
        return isinstance(media, dict) and "items" in media
    except (OSError, ValueError, TypeError, http.client.HTTPException):
        return False

def main():
    if sys.argv[1:] == ["--health"]:
        raise SystemExit(0 if health() else 1)
    settings = Settings.from_env()
    settings.validate()
    if os.getenv("SNR_WATARI") == "1" and (settings.local_dev or settings.host_rtsp_port):
        raise SystemExit("Watari requires remote mode and a dedicated RTSP reader")
    deadline = time.monotonic() + 45
    while True:
        try:
            data = request("http://127.0.0.1:9997/v3/paths/list")
            if isinstance(data, dict) and "items" in data:
                break
        except (OSError, ValueError, TypeError):
            pass
        if time.monotonic() >= deadline:
            raise SystemExit("MediaMTX control API did not become ready")
        time.sleep(1)
    bind = (["--host", "127.0.0.1", "--port", "8000"] if settings.local_dev
            else ["--uds", API_SOCKET])
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "snr_server.main:app",
                              *bind, "--workers", "1", "--no-proxy-headers"])

if __name__ == "__main__":
    main()

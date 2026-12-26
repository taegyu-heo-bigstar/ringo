"""Run from stdin in the isolated CI backend or a peer on its test bridge."""
import os
import socket
import stat
import sys
from contextlib import closing


def test_ingress():
    from deployment.docker.entrypoint import INGRESS, ServeConnection, health

    assert os.environ["SNR_LOCAL_DEV"] == "0"
    assert os.environ["SNR_OWNER_LOGIN"] == "fixture@example.invalid"
    assert os.environ["SNR_CRYPTO_MODE"] == "REQUIRED"
    directory = os.stat(os.path.dirname(INGRESS), follow_symlinks=False)
    assert stat.S_ISDIR(directory.st_mode) and directory.st_uid == 0
    assert stat.S_IMODE(directory.st_mode) == 0o700
    assert health()

    def status(path, headers, method="GET"):
        with closing(ServeConnection("localhost", timeout=5)) as connection:
            connection.request(method, path, headers=headers)
            return connection.getresponse().status

    owner = {"Tailscale-User-Login": "fixture@example.invalid"}
    bogus = {"X-SNR-User": "fixture@example.invalid",
             "X-SNR-URI": "/", "X-SNR-Forwarded-IP": "100.64.0.1"}
    for path in ("/", "/api/v1/health", "/api/v1/crypto/policy"):
        assert status(path, bogus) == 403
        assert status(path, {**bogus, "Tailscale-User-Login": "other@example.invalid"}) == 403
        assert status(path, {**owner, "X-SNR-User": "other", "X-SNR-URI": "/internal/access"}) == 200
        assert status(path, {**owner, "Origin": "https://other.invalid"}) == 403
    assert status("/api/v1/shinigami", owner) == 403
    assert status("/streams/hls/live/camera-1/index.m3u8", owner) == 403
    assert status("/streams/secure/live/camera-1/index.m3u8", owner) == 403
    assert status("/internal/access", owner) == 404
    assert status("/_snr_authorize", owner) == 404
    assert status("/internal/rtsp-auth", owner, "POST") == 404
    print("Private gateway identity, owner, origin and device checks passed")


def test_analysis_peer():
    # Resolve the alias on the isolated CI bridge. Prove connectivity first.
    host = "ringo-01"
    with socket.create_connection((host, 8554), timeout=5):
        pass
    for port in (8080, 8000, 8001, 8888, 9997):
        try:
            with socket.create_connection((host, port), timeout=3):
                raise AssertionError(f"Unexpected HTTP listener on test bridge: {port}")
        except ConnectionRefusedError:
            pass
    print("Test bridge reaches RTSP only, all five HTTP listeners refused")


if __name__ == "__main__":
    {"ingress": test_ingress, "peer": test_analysis_peer}[sys.argv[1]]()

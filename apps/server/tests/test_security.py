"""Exercise each 1.1 trust boundary through the FastAPI entry point."""
import os
import secrets
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from fastapi.testclient import TestClient

from snr_server.main import create_app
from snr_server.settings import Settings
from test_backend import FakeCapture
from test_crypto import exchange


HEALTH = "/api/v1/health"
POLICY = "/api/v1/crypto/policy"
ACCESS = "/internal/access"
RTSP = "/internal/rtsp-auth"
CAMERAS = "/api/v1/shinigami"
READ = {"action": "read", "protocol": "hls", "ip": "127.0.0.1", "path": "live/camera-1"}
OWNER = {"X-SNR-User": "owner@example.invalid"}
ORIGIN = "https://host.example.invalid"


@pytest.fixture
def remote(tmp_path, monkeypatch):
    monkeypatch.setenv("WATARI_DISCOVERY", "0")
    return Settings(db_path=tmp_path / "db", log_dir=tmp_path / "logs",
                    owner_login=OWNER["X-SNR-User"], public_origin=ORIGIN)


@pytest.fixture
def required(remote, tmp_path):
    if os.name != "posix":
        pytest.skip("POSIX key storage")
    with TemporaryDirectory(dir=tmp_path) as keys:
        yield replace(remote, crypto_mode="REQUIRED", crypto_experimental=True,
                      hls_protocol="HLS", hls_cdn_secret=secrets.token_hex(32),
                      key_store_path=Path(keys))


@pytest.mark.parametrize("peer", [("127.0.0.1", 50000), ("::1", 50000), ("192.0.2.1", 50000),
                                  ("testclient", 50000), None])
def test_direct_transport_cannot_claim_proxy_identity(remote, peer):
    # Even client=None is insufficient when the server address is a TCP endpoint.
    app = create_app(replace(remote, host_rtsp_port=8554), FakeCapture())
    with TestClient(app, client=peer) as client:
        client.headers.update({**OWNER, "Origin": ORIGIN, "X-Forwarded-For": "127.0.0.1"})
        for path in (HEALTH, POLICY, CAMERAS):
            assert client.get(path).status_code == 403
        assert client.get(ACCESS, headers={"X-SNR-URI": "/"}).status_code == 403
        client.headers.clear()
        assert client.post(RTSP, json=READ).status_code == 403


def test_local_dev_never_uses_the_remote_socket(remote, uds_client):
    local = replace(remote, local_dev=True, owner_login="", public_origin="")
    app = create_app(local, FakeCapture())
    with uds_client(app) as client:
        assert client.get(HEALTH).status_code == 403
    for host, expected in (("127.0.0.1", 200), ("::1", 200), ("192.0.2.1", 403), ("testclient", 403)):
        with TestClient(app, client=(host, 50000)) as client:
            assert client.get(HEALTH).status_code == expected


def test_reject_ambiguous_proxy_headers(remote, uds_client):
    with uds_client(create_app(remote, FakeCapture())) as client:
        headers = [*OWNER.items(), ("Origin", ORIGIN), ("Sec-Fetch-Site", "same-origin")]
        assert client.get(HEALTH, headers=headers).status_code == 200
        for name, value in (
            ("x-snr-user", remote.owner_login), ("X-SNR-User", "another"),
            ("Tailscale-User-Login", remote.owner_login), ("Tailscale-User-Name", "someone"),
            ("Tailscale-User-Profile-Pic", "pic"), ("X-SNR-Forwarded-IP", "100.64.0.1"),
            ("X-SNR-URI", "/"), ("origin", ORIGIN), ("Origin", "https://other.invalid"),
            ("sec-fetch-site", "cross-site"),
        ):
            response = client.get(HEALTH, headers=[*headers, (name, value)])
            assert response.status_code == 403, name
            assert response.headers["cache-control"] == "no-store"
        for extra in ({"Origin": "https://other.invalid"}, {"Sec-Fetch-Site": "cross-site"},
                      {"Sec-Fetch-Site": "same-origin, cross-site"}, {"Origin": ORIGIN + ", " + ORIGIN},
                      {"X-SNR-User": remote.owner_login + ", another"}):
            assert client.get(HEALTH, headers={**OWNER, **extra}).status_code == 403


def test_required_bootstrap_is_method_and_path_scoped(required, uds_client):
    with uds_client(create_app(required, FakeCapture())) as client:
        for path in (HEALTH, POLICY):
            assert client.get(path).status_code == 403
            assert client.get(path, headers=OWNER).status_code == 200
            assert client.post(path, json={}, headers=OWNER).status_code == 403
            assert client.get(path + "/", headers=OWNER).status_code == 403
        for action in ("enrollment/challenge", "enrollment/confirm", "auth/challenge", "auth/verify"):
            path = "/api/v1/crypto/" + action
            assert client.post(path, json={}).status_code == 403
            assert client.get(path, headers=OWNER).status_code == 403
            assert client.post(path, json={}, headers=OWNER).status_code == 422
        for path in ("/api/v1/version", "/api/v1/system/crypto/status", CAMERAS,
                     "/streams/secure/live/camera-1/index.m3u8"):
            assert client.get(path, headers=OWNER).status_code == 403
        assert client.post("/api/v1/crypto/auth/close", json={}, headers=OWNER).status_code == 403


def test_required_owner_origin_and_device_are_independent(required, uds_client):
    app = create_app(required, FakeCapture())
    keys = app.state.crypto.keys
    payload = keys.issue(ORIGIN)
    with uds_client(app) as client:
        client.headers.update({**OWNER, "Origin": ORIGIN})
        exchange(client, payload, "enroll")
        keys.approve(payload["device"])
        app.state.crypto.access.grant(keys.get(payload["device"]), "viewer", [])
        auth, _ = exchange(client, payload, "auth")
        session = {"X-SNR-Device-Session": auth["session"]}
        assert client.get(CAMERAS, headers=session).status_code == 200
        for extra in ({"Origin": "https://other.invalid"}, {"X-SNR-User": "other"}):
            assert client.get(CAMERAS, headers={**session, **extra}).status_code == 403
        for name in ("X-SNR-Device-Session", "X-SNR-Media-Request", "X-SNR-Media-Proof"):
            duplicates = [*session.items(), (name, "a"), (name, "b")]
            assert client.get(CAMERAS, headers=duplicates).status_code == 403
        keys.revoke(payload["device"])
        assert client.get(CAMERAS, headers=session).status_code == 403


def test_gateway_access_requires_owner_and_unique_uri(required, uds_client):
    with uds_client(create_app(required, FakeCapture())) as client:
        uri = {"X-SNR-URI": "/"}
        assert client.get(ACCESS, headers=uri).status_code == 403
        assert client.get(ACCESS, headers=OWNER).status_code == 403
        headers = {**OWNER, **uri}
        assert client.get(ACCESS, headers=headers).status_code == 204
        assert client.post(ACCESS, headers=headers, json={}).status_code == 403
        assert client.get(ACCESS, headers=[*headers.items(), *uri.items()]).status_code == 403
        headers["X-SNR-URI"] = "/streams/hls/live/camera-1/index.m3u8"
        assert client.get(ACCESS, headers=headers).status_code == 403


def test_publisher_callback_is_separate_and_opt_in(required, uds_client):
    with uds_client(create_app(required, FakeCapture())) as client:
        assert client.post(RTSP, json=READ).status_code == 403
    with uds_client(create_app(replace(required, host_rtsp_port=8554), FakeCapture())) as client:
        assert client.post(RTSP, json=READ).status_code == 204
        assert client.post(RTSP, json={**READ, "protocol": "rtsp"}).status_code == 403
        assert client.post(RTSP, json={**READ, "ip": "192.0.2.1"}).status_code == 403
        assert client.post(RTSP, content=b"{}").status_code == 415
        assert client.post(RTSP, json=READ, headers=OWNER).status_code == 403
        assert client.get(RTSP).status_code == 403
        for path in (RTSP + "/", "/internal/unknown", CAMERAS):
            assert client.post(path, json=READ).status_code == 403

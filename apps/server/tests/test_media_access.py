"""Exercise camera authorization when a media fetch is in flight."""
import os
import secrets
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from snr_server.infrastructure.crypto.primitives import (
    derive, media_aad, new_id, request_proof, unb64,
)
from snr_server.main import create_app
from snr_server.settings import Settings
from test_backend import FakeCapture
from test_crypto import exchange


NAMES = ("index.m3u8", "init.mp4", "segment.m4s")


def seed(settings):
    app = create_app(settings, FakeCapture())
    with TestClient(app, client=("127.0.0.1", 10000)) as client:
        for source in ("testsrc2", "other"):
            response = client.post("/api/v1/shinigami", json={"device_identifier": source})
            assert response.status_code == 201


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("WATARI_DISCOVERY", "0")
    settings = Settings(local_dev=True, db_path=tmp_path/"db", log_dir=tmp_path/"logs",
                        key_store_path=tmp_path/"keys")
    seed(settings)
    return settings


@pytest.mark.parametrize("name", NAMES)
def test_local_hls_checks_state_before_returning_bytes(local, monkeypatch, name):
    app = create_app(local, FakeCapture())
    path = "/streams/hls/live/camera-1/" + name
    def fetch(cid, filename, query, headers, method):
        assert (cid, filename, method) == (1, name, "GET")
        app.state.store.execute("UPDATE shinigami SET enabled=0 WHERE id=1")
        return 200, [("content-type", "application/octet-stream")], b"synthetic media"

    monkeypatch.setattr("snr_server.api.crypto_routes.fetch_local_hls", fetch)
    with TestClient(app, client=("127.0.0.1", 10000)) as client:
        assert client.get("/api/v1/access").json() == {"role":"local"}
        assert client.get("/internal/access", headers={"X-SNR-URI": path}).status_code == 204
        response = client.get(path)
        assert response.status_code == 403
        assert b"synthetic media" not in response.content
        assert client.get("/internal/access", headers={"X-SNR-URI": path}).status_code == 403


@pytest.fixture
def protected(local):
    if os.name != "posix":
        pytest.skip("POSIX key storage")
    settings = replace(local, crypto_mode="REQUIRED", crypto_experimental=True, hls_protocol="HLS",
                       hls_cdn_secret=secrets.token_hex(32))
    app = create_app(settings, FakeCapture())
    with TestClient(app, client=("127.0.0.1", 10000)) as client:
        crypto = app.state.crypto
        payload = crypto.keys.issue(crypto.origin)
        exchange(client, payload, "enroll")
        crypto.keys.approve(payload["device"])
        key = crypto.keys.get(payload["device"])
        crypto.access.grant(key, "viewer", [1])
        auth, context = exchange(client, payload, "auth")
        request_key = derive(unb64(payload["master"], 32), context, "media-request")

        def headers(path):
            identifier = new_id()
            return {"X-SNR-Device-Session": auth["session"], "X-SNR-Media-Request": identifier,
                    "X-SNR-Media-Proof": request_proof(request_key, media_aad(auth["session"], path, identifier))}

        yield app, client, key, headers


@pytest.mark.parametrize("name", NAMES)
def test_protected_video_uses_camera_scope_for_every_unit(protected, monkeypatch, name):
    app, client, key, headers = protected
    calls=[]
    def fetch(cid, filename, secret):
        calls.append((cid, filename))
        return b"synthetic media"

    monkeypatch.setattr("snr_server.api.crypto_routes.fetch_resource", fetch)
    for cid, status in [(2, 403), (1, 200)]:
        path=f"/streams/secure/live/camera-{cid}/{name}"
        assert client.get(path, headers=headers(path)).status_code == status
    assert calls == [(1, name)]
    plain = f"/streams/hls/live/camera-1/{name}"
    assert client.get("/internal/access", headers={"X-SNR-URI": plain}).status_code == 403
    assert client.get(plain, headers=headers(plain)).status_code == 403


@pytest.mark.parametrize("change,name", [("disabled","index.m3u8"), ("revoked","init.mp4"), ("unassigned","segment.m4s")])
def test_protected_fetch_revalidates_current_policy(protected, monkeypatch, change, name):
    app, client, key, headers = protected
    path = "/streams/secure/live/camera-1/" + name
    calls = []
    def fetch(cid, filename, secret):
        calls.append((cid, filename))
        if change == "disabled":
            app.state.store.execute("UPDATE shinigami SET enabled=0 WHERE id=1")
        elif change == "revoked":
            app.state.crypto.access.revoke(key)
        else:
            app.state.crypto.access.grant(key, "viewer", [2])
        return b"synthetic media"

    monkeypatch.setattr("snr_server.api.crypto_routes.fetch_resource", fetch)
    response = client.get(path, headers=headers(path))
    assert calls == [(1, name)]
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/json")


def test_protected_response_rechecks_after_sealing(protected, monkeypatch):
    app, client, key, headers = protected
    path = "/streams/secure/live/camera-1/segment.m4s"
    crypto = app.state.crypto
    seal = crypto.seal
    sealed = []

    def seal_then_disable(*args):
        result = seal(*args)
        sealed.append(True)
        app.state.store.execute("UPDATE shinigami SET enabled=0 WHERE id=1")
        return result

    monkeypatch.setattr("snr_server.api.crypto_routes.fetch_resource", lambda *_: b"synthetic media")
    monkeypatch.setattr(crypto, "seal", seal_then_disable)
    response = client.get(path, headers=headers(path))
    assert sealed == [True]
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/json")

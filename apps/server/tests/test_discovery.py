import json

from snr_server import discovery as d
from snr_server.main import create_app
from snr_server.settings import Settings
from test_crypto import exchange

ITEM = dict(role="ringo", id="ringo-01", name="현관", version="0.0.1", contract="1", status="running")
QUERY = dict(protocol="watari.discovery/1", kind="query", target="ringo", nonce="a" * 32)


def test_private_announcement_contract(monkeypatch):
    monkeypatch.setenv("RINGO_RTSP_PASSWORD", "never-return-this")
    for target in ("ringo", "all"):
        reply = d._reply(d._encode(dict(QUERY, target=target)), ITEM)
        assert json.loads(reply) == dict(ITEM, nonce=QUERY["nonce"], kind="offer", protocol=QUERY["protocol"])
        assert b"never-return-this" not in reply
    for change in ({"target": "misa"}, {"nonce": "1"}, {"protocol": "watari.discovery/2"},
                   {"url": "invalid"}, {"kind": "offer"}, {"target": []}):
        assert d._reply(d._encode({**QUERY, **change}), ITEM) is None
    for payload in (b"!", b"\xff", b" " * 512 + d._encode(QUERY)):
        assert d._reply(payload, ITEM) is None


def test_scan_requires_existing_owner(tmp_path, monkeypatch, uds_client):
    monkeypatch.delenv("WATARI_DISCOVERY", raising=False)
    settings = Settings(db_path=tmp_path / "db", log_dir=tmp_path / "logs",
                        owner_login="owner", public_origin="https://example.invalid",
                        crypto_mode="REQUIRED", crypto_experimental=True, hls_protocol="HLS",
                        hls_cdn_secret="ab"*32, key_store_path=tmp_path/"keys")
    path = "/api/v1/system/discovery"
    app = create_app(settings=settings)
    with uds_client(app) as c:
        assert c.post(path, json={}).status_code == 403
        c.headers.update({"x-snr-user": "owner"})
        assert c.post(path, json={}).status_code == 403
        crypto = app.state.crypto
        device = crypto.keys.issue(settings.public_origin)
        exchange(c, device, "enroll")
        crypto.keys.approve(device["device"])
        crypto.access.initialize_admin(crypto.keys.get(device["device"]), [])
        auth, _ = exchange(c, device, "auth")
        response = c.post(path, json={}, headers={"x-snr-device-session": auth["session"]})
        assert response.json() == {"state": "disabled", "items": []}

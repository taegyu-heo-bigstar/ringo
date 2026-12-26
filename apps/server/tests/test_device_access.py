"""Check local recovery and the server authorization matrix."""
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from snr_server.main import create_app
from snr_server.settings import Settings
from test_backend import FakeCapture
from test_crypto import exchange


@pytest.mark.skipif(os.name != "posix", reason="Private POSIX key store and TTY")
def test_local_recovery_and_access_matrix(tmp_path, monkeypatch, uds_client):
    monkeypatch.setenv("WATARI_DISCOVERY", "0")
    settings = Settings(db_path=tmp_path / "db", log_dir=tmp_path / "log",
                        owner_login="owner@example.invalid", public_origin="https://host.example.invalid",
                        crypto_mode="REQUIRED", crypto_experimental=True, hls_protocol="HLS",
                        hls_cdn_secret=secrets.token_hex(32), key_store_path=tmp_path / "keys",
                        host_rtsp_port=18554)
    capture = FakeCapture()
    disconnected = []
    monkeypatch.setattr(capture, "disconnect_publisher", lambda row: disconnected.append(row["id"]), raising=False)
    app = create_app(settings, capture)
    env = {
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
        "SNR_OWNER_LOGIN": settings.owner_login, "SNR_PUBLIC_ORIGIN": settings.public_origin,
        "SNR_CRYPTO_MODE": "REQUIRED", "SNR_CRYPTO_EXPERIMENTAL": "1", "SNR_HLS_PROTOCOL": "HLS",
        "SNR_HLS_CDN_SECRET": settings.hls_cdn_secret, "SNR_DB_PATH": str(settings.db_path),
        "SNR_KEY_STORE_PATH": str(settings.key_store_path),
    }
    cli = [sys.executable, "-m", "snr_server.infrastructure.crypto.local_admin"]

    def local(*args, expected=0, overrides=None):
        master, slave = os.openpty()
        try:
            result = subprocess.run([*cli, *map(str, args)], env={**env, **(overrides or {})}, stdin=slave,
                                    stdout=slave, stderr=slave, timeout=10)
            assert result.returncode == expected, args[0]
            os.set_blocking(master, False)
            return os.read(master, 4096).decode() if expected == 1 or args[0] == "revoke" else ""
        finally:
            os.close(slave)
            os.close(master)

    cameras = "/api/v1/shinigami"
    challenge = "/api/v1/crypto/auth/challenge"
    sessions = "/api/v1/sessions"
    with uds_client(app) as client:
        client.headers.update({"X-SNR-User": settings.owner_login, "Origin": settings.public_origin})

        def enroll():
            device = app.state.crypto.keys.issue(settings.public_origin)
            exchange(client, device, "enroll")
            local("approve", device["device"])
            assert client.post(challenge, json={"device": device["device"]}).status_code == 403
            return device

        def login(device):
            answer, _ = exchange(client, device, "auth")
            return {"X-SNR-Device-Session": answer["session"]}

        admin, reader, other, replacement = [enroll() for _ in range(4)]
        aid, rid, oid, nid = [d["device"] for d in (admin, reader, other, replacement)]
        assert subprocess.run([*cli, "init-admin", aid], env=env, capture_output=True,
                              input=b"", timeout=10).returncode == 2
        local("init-admin", aid, "--camera", 99, expected=2)
        local("init-admin", aid)
        local("init-admin", nid, expected=2)
        local("grant", nid, "--role", "admin", expected=2)
        active = login(admin)
        host = {"source_type": "host", "name": "host"}
        assert client.post(cameras, headers=active, json=host).status_code == 403
        local("allow-once", aid, "create")
        assert client.post(cameras, headers=active, json=host).status_code == 201
        assert client.post(cameras, headers=active, json=host).status_code == 403
        local("allow-once", aid, "create")
        assert client.post(cameras, headers=active, json={"device_identifier": "other"}).status_code == 201
        assert client.get(cameras, headers=active).json() == []
        local("grant", aid, "--role", "admin", "--camera", 1)
        local("grant", rid, "--role", "viewer", "--camera", 1)
        local("grant", oid, "--role", "viewer", "--camera", 2)
        assert client.get(cameras, headers=active).status_code == 403
        active, viewer, sibling = [login(d) for d in (admin, reader, other)]
        for headers, allowed, denied in [(active, 1, 2), (viewer, 1, 2), (sibling, 2, 1)]:
            assert [c["id"] for c in client.get(cameras, headers=headers).json()] == [allowed]
            assert client.get(f"{cameras}/{allowed}/status", headers=headers).status_code == 200
            for tail in ("", "/status", "/endpoints"):
                assert client.get(f"{cameras}/{denied}{tail}", headers=headers).status_code == 403
            assert client.get(f"/streams/secure/live/camera-{denied}/index.m3u8",
                              headers=headers).status_code == 403
            assert client.post(sessions, headers=headers,
                               json={"shinigami_id": denied, "protocol": "HLS"}).status_code == 403
        row = app.state.store.one("SELECT * FROM shinigami WHERE id=1")
        credentials = cameras + "/1/publish-credentials"
        for headers in (active, viewer, sibling):
            assert client.post(credentials, headers=headers, json={}).status_code == 403
            assert client.post(cameras+"/1/disable", headers=headers, json={}).status_code == 403
        assert app.state.store.one("SELECT * FROM shinigami WHERE id=1") == row
        assert app.state.store.all("SELECT * FROM host_publisher") == []
        assert disconnected == []
        assert client.get("/api/v1/death-note", headers=viewer).status_code == 403
        assert client.get("/api/v1/death-note", headers=active).status_code == 200
        session = client.post(sessions, headers=viewer, json={"shinigami_id": 1, "protocol": "HLS"})
        assert session.status_code == 201
        foreign = client.post(sessions, headers=sibling, json={"shinigami_id": 2, "protocol": "HLS"})
        assert foreign.status_code == 201
        rows = app.state.store.all("SELECT id,shinigami_id FROM death_note ORDER BY shinigami_id")
        first, second = [row["id"] for row in rows]
        assert client.get("/api/v1/access", headers=active).json() == {"role": "admin"}
        assert client.get("/api/v1/access", headers=viewer).json() == {"role": "viewer"}
        assert client.get("/api/v1/access").status_code == 403
        assert [row["id"] for row in client.get("/api/v1/death-note?limit=1", headers=active).json()] == [first]
        assert client.get("/api/v1/death-note?shinigami_id=2", headers=active).json() == []
        assert client.get(f"/api/v1/death-note/{second}", headers=active).status_code == 404
        assert client.get(f"/api/v1/death-note/{first}", headers=active).status_code == 200
        app.state.faults.observe("STR_NOT_READY", True, 1)
        app.state.faults.observe("STR_NOT_READY", True, 2)
        app.state.supervisor.retries = {1: {"attempts": 1, "next": 0}, 2: {"attempts": 1, "next": 0}}
        diagnostics = client.get("/api/v1/system/status", headers=active).json()
        assert diagnostics["active_sessions"] == 1 and set(diagnostics["recovery"]) == {"1"}
        assert {item["camera_id"] for item in diagnostics["faults"]["active"]} == {1}
        faults = client.get("/api/v1/system/faults?limit=1", headers=active).json()
        assert [item["camera_id"] for item in faults["recent"]] == [1]
        assert all(d["identifier"] != "other" for d in client.get("/api/v1/devices/cameras", headers=active).json())
        for route in ("/api/v1/system/status", "/api/v1/system/faults", "/api/v1/devices/cameras"):
            assert client.get(route, headers=viewer).status_code == 403
        heartbeat = f"{sessions}/{session.json()['session_id']}/heartbeat"
        assert client.post(heartbeat, headers=active, json={}).status_code == 403
        assert client.post(heartbeat, headers=viewer, json={}).status_code == 200

        local("allow-once", rid, "credentials", "--camera", 1, expected=2)
        local("allow-once", aid, "credentials", "--camera", 2, expected=2)
        local("allow-once", aid, "credentials", "--camera", 1)
        app.state.store.execute("UPDATE device_action SET expires_at=0 WHERE device_id=?", (aid,))
        assert client.post(credentials, headers=active, json={}).status_code == 403
        assert app.state.store.all("SELECT * FROM host_publisher") == []
        local("allow-once", aid, "credentials", "--camera", 1)
        assert client.post(credentials, headers=viewer, json={}).status_code == 403
        assert client.post(cameras+"/1/disable", headers=active, json={}).status_code == 403
        assert client.post(credentials, headers=active, json={}).status_code == 200
        assert client.post(credentials, headers=active, json={}).status_code == 403
        assert disconnected == [1]
        local("allow-once", aid, "update", "--camera", 1)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda description: client.patch(
                cameras+"/1", headers=active, json={"description": description}).status_code,
                ("first", "second")))
        assert sorted(results) == [200, 403]

        local("recover-admin", aid, nid, "--camera", 99, expected=2)
        assert client.get(cameras, headers=active).status_code == 200
        local("recover-admin", aid, nid, "--camera", 2)
        assert client.get(cameras, headers=active).status_code == 403
        assert client.post(challenge, json={"device": aid}).status_code == 403
        assert [c["id"] for c in client.get(cameras, headers=login(replacement)).json()] == [2]
        assert client.get(cameras, headers=sibling).status_code == 200
        key_path = settings.key_store_path / (rid + ".json")
        key_path.chmod(0o644)
        try:
            partial = local("revoke", rid, expected=1)
            assert "Ended 1 active playback session" in partial
            assert "Device key revocation pending" in partial
            assert "Tailnet removal requires separate operator verification" in partial
            assert client.post(challenge, json={"device": rid}).status_code == 403
        finally:
            key_path.chmod(0o600)
        assert "Ended 0 active playback session" in local("revoke", rid)
        local("revoke", rid)
        assert client.post(heartbeat, headers=viewer, json={}).status_code == 403
        assert client.get(cameras, headers=sibling).status_code == 200
        lost_row = app.state.store.one("SELECT status,termination_reason FROM death_note WHERE device_id=?", (rid,))
        assert lost_row == {"status": "UNKNOWN", "termination_reason": "DEVICE_REVOKED"}
        assert app.state.store.one("SELECT status FROM death_note WHERE device_id=?", (oid,)) == {"status":"ACTIVE"}

        bad_db = tmp_path / "unavailable"
        bad_db.mkdir()
        partial = local("revoke", oid, expected=1, overrides={"SNR_DB_PATH": str(bad_db)})
        assert "App permissions and playback session closure pending" in partial
        assert "Device key revoked" in partial
        assert client.get(cameras, headers=sibling).status_code == 403
        assert "Ended 1 active playback session" in local("revoke", oid)
        new_admin = login(replacement)
        assert client.get(cameras, headers=new_admin).status_code == 200

        original_one = app.state.store.one

        def revoke_during_camera_lookup(sql, params=()):
            row = original_one(sql, params)
            if sql == "SELECT * FROM shinigami WHERE id=?" and params == (2,):
                local("revoke", nid)
            return row

        monkeypatch.setattr(app.state.store, "one", revoke_during_camera_lookup)
        assert client.post(sessions, headers=new_admin, json={
            "shinigami_id": 2, "protocol": "HLS",
        }).status_code == 403
        assert app.state.store.all("SELECT id FROM death_note WHERE device_id=?", (nid,)) == []

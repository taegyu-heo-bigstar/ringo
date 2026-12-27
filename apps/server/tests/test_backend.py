from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from snr_server.main import create_app
from snr_server.settings import Settings
from snr_server.infrastructure.capture import build_command

class FakeCapture:
    def __init__(self):
        self.running = set()
    def devices(self):
        return [{"identifier":"testsrc2","path":"testsrc2","label":"Test","kind":"lavfi"},
                {"identifier":"other","path":"other","label":"Other","kind":"lavfi"}]
    def start(self, row):
        self.running.add(row["id"])
    def stop(self, cid):
        self.running.discard(cid)
    def stop_all(self):
        self.running.clear()
    def status(self, row):
        return "DISABLED" if not row["enabled"] else ("ONLINE" if row["id"] in self.running else "OFFLINE")

@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(db_path=tmp_path/"test.db", log_dir=tmp_path, local_dev=True), FakeCapture())
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        yield c

def summon(client, **extra):
    r=client.post("/api/v1/shinigami",json={"device_identifier":"testsrc2",**extra})
    assert r.status_code == 201, r.text
    return r.json()

def test_camera_and_duplicate(client):
    row=summon(client)
    assert row["name"] == "ryuk" and row["status"] == "ONLINE"
    assert client.post("/api/v1/shinigami",json={"device_identifier":"testsrc2"}).status_code==409
    second=summon(client,device_identifier="other")
    assert second["name"]=="rem"

def test_session_history_and_rename(client):
    row=summon(client)
    session=client.post("/api/v1/sessions",json={"shinigami_id":row["id"],"protocol":"LL-HLS"})
    assert session.status_code==201
    sid=session.json()["session_id"]
    assert client.post(f"/api/v1/sessions/{sid}/heartbeat",json={}).status_code==200
    r=client.patch(f"/api/v1/shinigami/{row['id']}",json={"name":"sidoh"})
    assert r.json()["stream_path"]==row["stream_path"]
    first=client.post(f"/api/v1/sessions/{sid}/close",json={"reason":"USER_STOP"}).json()
    second=client.post(f"/api/v1/sessions/{sid}/close",json={"reason":"PLAYBACK_ERROR"}).json()
    assert first==second
    assert first["cause_of_death"]=="Heart Attack"
    assert client.get("/api/v1/death-note").json()[0]["shinigami_name"]=="sidoh"

def test_timeout_and_disabled_camera(client):
    row=summon(client)
    sid=client.post("/api/v1/sessions",json={"shinigami_id":row["id"],"protocol":"LL-HLS"}).json()["session_id"]
    old=(datetime.now(timezone.utc)-timedelta(minutes=2)).isoformat(timespec="microseconds")
    client.app.state.store.execute("UPDATE death_note SET started_at=?,last_seen_at=? WHERE session_id=?",(old,old,sid))
    assert client.get("/api/v1/death-note").json()[0]["status"]=="TIMEOUT"
    assert client.post(f"/api/v1/shinigami/{row['id']}/disable",json={}).status_code==200
    assert client.get(f"/api/v1/shinigami/{row['id']}/endpoints").status_code==409
    assert client.get("/internal/access",headers={"x-snr-uri":"/streams/hls/"+row["stream_path"]+"/index.m3u8"}).status_code==403

def test_reject_invalid_input_and_origin(client):
    assert client.post("/api/v1/shinigami",json={"device_identifier":"missing"}).status_code==422
    assert client.post("/api/v1/shinigami",json={"device_identifier":"testsrc2","name":"bad/name"}).status_code==422
    assert client.post("/api/v1/shinigami",json={"device_identifier":"testsrc2"},headers={"Origin":"https://foreign.invalid"}).status_code==403

def test_production_identity(tmp_path, uds_client):
    cfg=Settings(db_path=tmp_path/"test.db",log_dir=tmp_path,owner_login="owner@example.invalid",
                 public_origin="https://host.example.invalid", crypto_mode="REQUIRED",
                 crypto_experimental=True, hls_protocol="HLS", hls_cdn_secret="ab"*32,
                 key_store_path=tmp_path/"keys")
    with uds_client(create_app(cfg,FakeCapture())) as c:
        assert c.get("/api/v1/health").status_code==403
        assert c.get("/api/v1/health",headers={"x-snr-user":"wrong@example.invalid"}).status_code==403
        assert c.get("/api/v1/health",headers={"x-snr-user":cfg.owner_login}).status_code==200

def test_ffmpeg_args(client):
    row=summon(client)
    args=build_command("ffmpeg",row,{"kind":"lavfi","path":"testsrc2"})
    assert args[-1]=="rtsp://127.0.0.1:8554/live/camera-1"
    assert "libx264" in args and "testsrc2=size=1280x720:rate=30" in args


@pytest.mark.parametrize("offset, status", [(0, 200), (-1, 422), (2**63-1, 200), (2**63, 422)])
def test_history_offset_must_fit_sqlite_integer(client, offset, status):
    response = client.get("/api/v1/death-note", params={"offset": offset})
    assert response.status_code == status

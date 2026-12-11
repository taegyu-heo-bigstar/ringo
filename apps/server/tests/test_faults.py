import threading
from datetime import datetime, timedelta, timezone

from snr_server.infrastructure.capture import CaptureManager
from snr_server.infrastructure.faults import FaultManager
from snr_server.application.supervisor import Supervisor
from test_backend import client, summon

def test_journal_transition_and_persistence(tmp_path):
    now = [0]
    f = FaultManager(tmp_path, clock=lambda: now[0])
    f.open()
    f.observe("ENC_PROCESS_EXITED", True, 1)
    f.observe("ENC_PROCESS_EXITED", True, 1)
    assert len(f.snapshot()["active"]) == 1
    assert len(f.snapshot()["recent"]) == 1
    f.observe("ENC_PROCESS_EXITED", False, 1)
    f.event("SEC_ACCESS_DENIED")
    f.event("SEC_ACCESS_DENIED")
    assert len(f.snapshot()["recent"]) == 3
    f.close()
    g = FaultManager(tmp_path)
    g.open()
    assert len(g.snapshot()["recent"]) == 3
    assert g.snapshot()["active"] == []
    g.close()

class FakeStore:
    def all(self, sql):
        return [{"id":1,"enabled":1}]
    def finish_open(self, reason, camera_id):
        assert reason == "CAMERA_FAULT_RECOVERY"

class BrokenCapture:
    def __init__(self):
        self.starts = 0
        self.available = True
        self.online = False
    def paths(self):
        return {} if self.available else None
    def inspect(self, row, paths):
        return ("ONLINE", None) if self.online else ("ERROR","ENC_PROCESS_EXITED")
    def start(self, row):
        self.starts += 1

def test_recovery_budget(tmp_path):
    now = [0]
    faults = FaultManager(tmp_path, clock=lambda:now[0])
    capture = BrokenCapture()
    s = Supervisor(FakeStore(),capture,faults,threading.RLock(),tmp_path,clock=lambda:now[0])
    s.sample_resources = lambda: None
    capture.available=False
    s.tick()
    assert capture.starts==0
    capture.available=True
    for value in [0,1,29,30,60,90,91,300]:
        now[0]=value
        s.tick()
    assert capture.starts==3
    assert any(e["code"]=="DEP_RECOVERY_EXHAUSTED" for e in faults.snapshot()["active"])
    capture.online=True
    now[0]=310
    s.tick()
    now[0]=371
    s.tick()
    assert not any(e["code"]=="DEP_RECOVERY_EXHAUSTED" for e in faults.snapshot()["active"])
    assert 1 not in s.retries

def test_ffmpeg_stall(tmp_path, monkeypatch):
    cap=CaptureManager(tmp_path)
    class Proc:
        def poll(self):
            return None
    cap.processes[1]=Proc()
    cap.started[1]=0
    cap.progress[1]={"frame":25,"last":10}
    monkeypatch.setattr("snr_server.infrastructure.capture.time.monotonic",lambda:31)
    status,code=cap.inspect({"id":1,"enabled":1,"stream_path":"live/camera-1"},{"live/camera-1":{"ready":True}})
    assert (status,code)==("ERROR","ENC_PROCESS_STALLED")

def test_fault_api(client):
    row=summon(client)
    r=client.post("/api/v1/system/faults/client",json={"code":"PLY_FRAME_FREEZE","camera_id":row["id"]})
    assert r.status_code==202
    assert client.post("/api/v1/system/faults/client",json={"code":"DB_CORRUPTED"}).status_code==422
    result=client.get("/api/v1/system/faults").json()
    assert any(e["code"]=="PLY_FRAME_FREEZE" and e["source"]=="client_report" for e in result["recent"])
    assert client.get("/api/v1/system/status").status_code==200

def test_session_timeout_event(client):
    row=summon(client)
    sid=client.post("/api/v1/sessions",json={"shinigami_id":row["id"],"protocol":"LL-HLS"}).json()["session_id"]
    old=(datetime.now(timezone.utc)-timedelta(minutes=2)).isoformat(timespec="microseconds")
    client.app.state.store.execute("UPDATE death_note SET started_at=?,last_seen_at=? WHERE session_id=?",(old,old,sid))
    client.get("/api/v1/death-note")
    assert any(e["code"]=="SES_HEARTBEAT_TIMEOUT" for e in client.get("/api/v1/system/faults").json()["recent"])

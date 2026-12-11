import pytest
from snr_server.domain.tailscale_version import assess, host_advisory
from snr_server.main import create_app
from snr_server.settings import Settings
from fastapi.testclient import TestClient
from test_backend import FakeCapture

@pytest.mark.parametrize("raw,status",[
    ("1.99.9","BELOW_RECOMMENDED"),("v1.105.12","BELOW_RECOMMENDED"),
    ("1.106","MEETS_RECOMMENDATION"),("1.106.0","MEETS_RECOMMENDATION"),
    ("1.106.1-tabc123-gdef456","MEETS_RECOMMENDATION"),
    ("1.110.0","MEETS_RECOMMENDATION"),("2.0.0","MEETS_RECOMMENDATION"),
    ("1.106.0-rc1","UNKNOWN"),("nonsense","UNKNOWN"),(None,"UNKNOWN")])
def test_version_advisory(raw,status):
    data=assess(raw)
    assert data["status"]==status
    assert data["minimum_supported"] is None
    assert data["pqc_handshake"]=="UNKNOWN"

def test_old_host_remains_operational(tmp_path,monkeypatch):
    monkeypatch.setenv("SNR_TAILSCALE_HOST_VERSION","1.104.0")
    app=create_app(Settings(db_path=tmp_path/"db",log_dir=tmp_path/"logs",local_dev=True),FakeCapture())
    with TestClient(app) as client:
        health=client.get("/api/v1/health")
        assert health.status_code==200
        assert health.json()["tailscale"]["status"]=="BELOW_RECOMMENDED"
        assert client.post("/api/v1/shinigami",json={"device_identifier":"testsrc2"}).status_code==201
        assert client.get("/api/v1/shinigami").status_code==200

def test_unknown_is_not_failure(monkeypatch):
    monkeypatch.delenv("SNR_TAILSCALE_HOST_VERSION",raising=False)
    monkeypatch.setattr("snr_server.domain.tailscale_version.probe_daemon",lambda:None)
    assert host_advisory()["status"]=="UNKNOWN"

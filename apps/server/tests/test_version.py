from pathlib import Path
from fastapi.testclient import TestClient
from snr_server.main import create_app
from snr_server.settings import Settings
from snr_server.version import VERSION, metadata

def test_version_api(tmp_path):
    settings=Settings(db_path=tmp_path/"db.sqlite",log_dir=tmp_path/"logs",local_dev=True)
    with TestClient(create_app(settings=settings), client=("127.0.0.1", 50000)) as c:
        result=c.get("/api/v1/version")
        assert result.status_code==200
        assert result.json()==metadata("backend")
        assert result.json()["version"]==VERSION==c.get("/api/v1/health").json()["version"]
        assert result.json()["contracts"]["ringo.http"]=="1"

def test_version_requires_existing_owner_auth(tmp_path, uds_client):
    settings=Settings(db_path=tmp_path/"db.sqlite",log_dir=tmp_path/"logs",owner_login="owner",
                      public_origin="https://example.invalid", crypto_mode="REQUIRED",
                      crypto_experimental=True, hls_protocol="HLS", hls_cdn_secret="ab"*32,
                      key_store_path=tmp_path/"keys")
    with uds_client(create_app(settings=settings)) as c:
        assert c.get("/api/v1/version").status_code==403
        assert c.get("/api/v1/version",headers={"x-snr-user":"owner"}).status_code==403

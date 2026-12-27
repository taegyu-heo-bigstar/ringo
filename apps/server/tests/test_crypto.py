import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from snr_server.infrastructure.crypto.primitives import *
from snr_server.infrastructure.crypto.key_store import KeyStore
from snr_server.application.device_access import DeviceAccess
from snr_server.infrastructure.persistence.database import Store
from snr_server.infrastructure.crypto.media import validate_playlist, UnsupportedMedia
from snr_server.settings import Settings
from snr_server.main import create_app
from test_backend import FakeCapture

def test_aes_known_answer_and_tamper():
    # NIST AES-256-GCM: all-zero key/nonce, empty plaintext and AAD.
    env=encrypt(bytes(32),0,b"",b"")
    assert env.hex()=="000000000000000000000000530f8afbc74536b9a963b4f1c4cb738b"
    assert decrypt(bytes(32),env,b"")==b""
    with pytest.raises(InvalidTag):
        decrypt(bytes(32),env,b"changed")
    with pytest.raises(ValueError):
        encrypt(bytes(32),MAX_UNITS,b"",b"")

def test_profile_rejects_unsafe_manifest():
    assert validate_playlist(b'#EXTM3U\n#EXT-X-MAP:URI="init.mp4"\nseg1.mp4\n')
    for line in (b'../private.mp4',b'https://foreign.invalid/a.mp4',b'#EXT-X-PART:URI="part.mp4"'):
        with pytest.raises(UnsupportedMedia):
            validate_playlist(b'#EXTM3U\n'+line+b'\n')

def exchange(client,payload,purpose):
    path="enrollment" if purpose=="enroll" else "auth"
    data=client.post("/api/v1/crypto/"+path+"/challenge",json={"device":payload["device"]}).json()
    cn=b64(bytes(range(32)))
    ctx=transcript(purpose,data["origin"],payload["device"],data["challenge"],data["server_nonce"],cn)
    master=unb64(payload["master"],32)
    body={"device":payload["device"],"challenge":data["challenge"],"client_nonce":cn,
          "proof":proof(master,ctx,"client-proof")}
    endpoint="/api/v1/crypto/"+path+("/confirm" if purpose=="enroll" else "/verify")
    res=client.post(endpoint,json=body)
    assert res.status_code==200,res.text
    answer=res.json()
    assert client.post(endpoint,json=body).status_code==403
    binding=b"VERIFIED" if purpose=="enroll" else answer["session"].encode("ascii")
    assert matches(proof(master,ctx,"server-proof",binding),answer["proof"])
    return answer,ctx

@pytest.mark.skipif(os.name!="posix",reason="POSIX key storage prototype")
def test_enrollment_media_replay_revocation(tmp_path,monkeypatch):
    cfg=Settings(db_path=tmp_path/"test.db",log_dir=tmp_path/"logs",local_dev=True,
                 crypto_mode="REQUIRED",crypto_experimental=True,hls_protocol="HLS",
                 hls_cdn_secret="ab"*32,
                 key_store_path=tmp_path/"keys")
    keys=KeyStore(cfg.key_store_path)
    payload=keys.issue("http://127.0.0.1:8080")
    assert keys.get(payload["device"])["state"]=="PENDING"
    with TestClient(create_app(cfg,FakeCapture()), client=("127.0.0.1", 50000)) as client:
        assert client.get("/api/v1/shinigami").status_code==403
        assert client.get("/internal/access",headers={"x-snr-uri":"/streams/hls/live/camera-1/index.m3u8"}).status_code==403
        exchange(client,payload,"enroll")
        keys.approve(payload["device"])
        access = DeviceAccess(Store(cfg.db_path))
        key = keys.get(payload["device"])
        access.initialize_admin(key, [])
        access.allow_once(key, "create", None)
        auth,ctx=exchange(client,payload,"auth")
        headers={"x-snr-device-session":auth["session"]}
        res=client.post("/api/v1/shinigami",headers=headers,json={"device_identifier":"testsrc2"})
        assert res.status_code==201,res.text
        cid=res.json()["id"]
        access.grant(key, "admin", [cid])
        auth,ctx=exchange(client,payload,"auth")
        master=unb64(payload["master"],32)
        token=auth["session"]
        headers={"x-snr-device-session":token}
        endpoint=client.get(f"/api/v1/shinigami/{cid}/endpoints",headers=headers).json()[0]["url"]
        monkeypatch.setattr("snr_server.api.crypto_routes.fetch_resource",lambda cid,name,secret:b"#EXTM3U\n")
        request_id=new_id()
        aad=media_aad(token,endpoint,request_id)
        headers.update({"x-snr-media-request":request_id,
                        "x-snr-media-proof":request_proof(derive(master,ctx,"media-request"),aad)})
        res=client.get(endpoint,headers=headers)
        assert res.status_code==200,res.text
        assert decrypt(derive(master,ctx,"media"),res.content,aad)==b"#EXTM3U\n"
        assert client.get(endpoint,headers=headers).status_code==403
        keys.revoke(payload["device"])
        assert client.get("/api/v1/shinigami",headers=headers).status_code==403
        assert keys.get(payload["device"])["state"]=="REVOKED"
        assert "master" not in keys.get(payload["device"])

def _local_admin_states(cfg):
    # Only list synthetic metadata on a private terminal. Never issue a QR or log output.
    env = {
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
        "SNR_LOCAL_DEV": "1", "SNR_CRYPTO_MODE": "REQUIRED",
        "SNR_CRYPTO_EXPERIMENTAL": "1", "SNR_HLS_PROTOCOL": "HLS",
        "SNR_HLS_CDN_SECRET": cfg.hls_cdn_secret,
        "SNR_KEY_STORE_PATH": str(cfg.key_store_path),
        "SNR_DB_PATH": str(cfg.db_path),
    }
    master, slave = os.openpty()
    with os.fdopen(master, "rb") as output, os.fdopen(slave, "wb") as terminal:
        subprocess.run([sys.executable, "-m", "snr_server.infrastructure.crypto.local_admin", "list"],
                       stdin=terminal, stdout=terminal, stderr=subprocess.DEVNULL,
                       env=env, check=True, timeout=10)
        os.set_blocking(master, False)
        rows = json.loads(output.read())
    return {row["device"]: (row["key_id"], row["state"]) for row in rows}


@pytest.mark.skipif(os.name != "posix", reason="POSIX key storage and local terminal")
def test_isolated_backup_restore(tmp_path, monkeypatch):
    monkeypatch.setenv("WATARI_DISCOVERY", "0")
    with TemporaryDirectory(dir=tmp_path) as workspace:
        root = Path(workspace)

        def settings(folder):
            return Settings(db_path=folder / "test.db", log_dir=folder / "logs", local_dev=True,
                            crypto_mode="REQUIRED", crypto_experimental=True, hls_protocol="HLS",
                            hls_cdn_secret=secrets.token_hex(32), key_store_path=folder / "keys")

        source, restored = settings(root / "source"), settings(root / "restore")
        keys = KeyStore(source.key_store_path)
        active, lost = [keys.issue("http://127.0.0.1:8080") for _ in range(2)]
        cameras = "/api/v1/shinigami"
        with TestClient(create_app(source, FakeCapture()), client=("127.0.0.1", 50000)) as client:
            for device in (active, lost):
                exchange(client, device, "enroll")
                keys.approve(device["device"])
            keys.revoke(lost["device"])
            access = DeviceAccess(Store(source.db_path))
            key = keys.get(active["device"])
            access.initialize_admin(key, [])
            auth, _ = exchange(client, active, "auth")
            previous = {"x-snr-device-session": auth["session"]}
            for identifier in ("testsrc2", "other"):
                access.allow_once(key, "create", None)
                response = client.post(cameras, headers=previous, json={"device_identifier": identifier})
                assert response.status_code == 201
            access.grant(key, "admin", [1, 2])

        # The app is stopped. Keep the expected states independent of the backup.
        latest = {
            active["device"]: (active["key_id"], "ACTIVE"),
            lost["device"]: (lost["key_id"], "REVOKED"),
        }
        assert _local_admin_states(source) == latest
        snapshot = root / "backup.db"
        snapshot.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(source.db_path)) as db, closing(sqlite3.connect(snapshot)) as backup:
            db.backup(backup)
        contents = snapshot.read_bytes()
        assert not any(d["master"].encode() in contents for d in (active, lost))

        # The wrapping key lives only in memory. The encrypted archive is separate from SQLite.
        cipher = Fernet(Fernet.generate_key())
        archive = root / "keys.enc"
        archive.touch(mode=0o600, exist_ok=False)
        records = {p.name: p.read_text() for p in source.key_store_path.glob("*.json")}
        archive.write_bytes(cipher.encrypt(json.dumps(records).encode()))

        KeyStore(restored.key_store_path).prepare()
        restored.db_path.touch(mode=0o600, exist_ok=False)
        shutil.copyfile(snapshot, restored.db_path)
        with closing(sqlite3.connect(restored.db_path)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            assert db.execute("PRAGMA user_version").fetchone() == (3,)
        for name, record in json.loads(cipher.decrypt(archive.read_bytes())).items():
            path = restored.key_store_path / name
            path.touch(mode=0o600, exist_ok=False)
            path.write_text(record)
        assert _local_admin_states(restored) == latest

        with TestClient(create_app(restored, FakeCapture()), client=("127.0.0.1", 50000)) as client:
            assert client.get(cameras, headers=previous).status_code == 403
            denied = client.post("/api/v1/crypto/auth/challenge", json={"device": lost["device"]})
            assert denied.status_code == 403
            auth, _ = exchange(client, active, "auth")
            response = client.get(cameras, headers={"x-snr-device-session": auth["session"]})
            assert response.status_code == 200
            assert [(r["device_identifier"], r["stream_path"], r["status"]) for r in response.json()] == [
                ("testsrc2", "live/camera-1", "ONLINE"), ("other", "live/camera-2", "ONLINE")]


def test_required_policy_explicit_optin():
    with pytest.raises(ValueError):
        Settings(local_dev=True,crypto_mode="REQUIRED").validate()

def test_shared_interop_vector():
    from snr_server.domain.contracts import load_contract
    v=load_contract("crypto-test-vector.json")
    master=bytes.fromhex(v["master_hex"])
    ctx=v["context"].encode()
    aad=v["aad"].encode()
    assert proof(master,ctx,"client-proof")==v["client_proof"]
    assert proof(master,ctx,"server-proof",b"test-session")==v["server_proof"]
    assert request_proof(derive(master,ctx,"media-request"),aad)==v["media_proof"]
    assert encrypt(derive(master,ctx,"media"),0,v["plaintext"].encode(),aad).hex()==v["envelope_hex"]
    assert decrypt(derive(master,ctx,"media"),bytes.fromhex(v["envelope_hex"]),aad)==v["plaintext"].encode()

def test_required_internal_cdn_credential():
    cfg=dict(local_dev=True,crypto_mode="REQUIRED",crypto_experimental=True,hls_protocol="HLS")
    for secret in ("","invalid","a"*63,"g"*64):
        with pytest.raises(ValueError):
            Settings(**cfg,hls_cdn_secret=secret).validate()
    Settings(**cfg,hls_cdn_secret="ab"*32).validate()
    Settings(local_dev=True).validate()

def test_fetch_resource_uses_internal_cdn_auth(monkeypatch):
    from snr_server.infrastructure.crypto import media
    import io
    class Response(io.BytesIO):
        status=200

        def getheader(self, name):
            return None

    class Opener:
        def open(self, request, timeout):
            assert request.full_url=="http://127.0.0.1:8888/live/camera-1/index.m3u8"
            assert request.get_header("Authorization")=="Bearer "+"ab"*32
            assert timeout==10
            return Response(b"#EXTM3U\nvideo1_stream.m3u8\n")
    monkeypatch.setattr(media.urllib.request,"build_opener",lambda *args:Opener())
    assert media.fetch_resource(1,"index.m3u8","ab"*32).startswith(b"#EXTM3U")
    with pytest.raises(UnsupportedMedia):
        media.fetch_resource(1,"index.m3u8","")
    for uri in (b"video1_stream.m3u8?session=123",b"//foreign.invalid/seg.mp4"):
        with pytest.raises(UnsupportedMedia):
            validate_playlist(b"#EXTM3U\n"+uri+b"\n")

def test_internal_redirect_cannot_forward_cdn_credential():
    from snr_server.infrastructure.crypto.media import LocalRedirect
    import urllib.request
    h=LocalRedirect("/live/camera-1/")
    req=urllib.request.Request("http://127.0.0.1:8888/live/camera-1/index.m3u8",
                               headers={"Authorization":"Bearer "+"ab"*32})
    for url in ("http://foreign.invalid/live/camera-1/index.m3u8",
                "http://127.0.0.1:8888/live/camera-2/index.m3u8",
                "http://127.0.0.1:8888/live/camera-1/index.m3u8?session=123"):
        with pytest.raises(UnsupportedMedia):
            h.redirect_request(req,None,302,"",{},url)

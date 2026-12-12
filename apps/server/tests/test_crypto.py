import os
import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from snr_server.infrastructure.crypto.primitives import *
from snr_server.infrastructure.crypto.key_store import KeyStore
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
    with TestClient(create_app(cfg,FakeCapture())) as client:
        assert client.get("/api/v1/shinigami").status_code==403
        assert client.get("/internal/access",headers={"x-snr-uri":"/streams/hls/live/camera-1/index.m3u8"}).status_code==403
        exchange(client,payload,"enroll")
        keys.approve(payload["device"])
        auth,ctx=exchange(client,payload,"auth")
        master=unb64(payload["master"],32)
        token=auth["session"]
        headers={"x-snr-device-session":token}
        res=client.post("/api/v1/shinigami",headers=headers,json={"device_identifier":"testsrc2"})
        assert res.status_code==201,res.text
        cid=res.json()["id"]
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

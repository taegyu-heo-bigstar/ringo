"""Isolated CI-only encrypted HLS HTTP + Chromium checks. Never log secret payloads."""
import json
import os
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlsplit
from snr_server.infrastructure.crypto.primitives import (
    b64, unb64, new_id, transcript, proof, matches, derive, media_aad, request_proof, decrypt)
from playwright.sync_api import sync_playwright

BASE="http://127.0.0.1:8080"
PREFIX="/streams/secure/live/camera-"

def admin(code,*args):
    # A synthetic CI-only bypass of the human CLI; no production keys.
    result=subprocess.run(["docker","compose","exec","-T","backend","python","-c",code,*args],
                          capture_output=True,text=True,timeout=15)
    if result.returncode:
        raise RuntimeError("Isolated local admin operation failed")
    return result.stdout

def issue():
    return json.loads(admin("import json; from snr_server.settings import Settings; from snr_server.infrastructure.crypto.key_store import KeyStore; print(json.dumps(KeyStore(Settings.from_env().key_store_path).issue('http://127.0.0.1:8080')))"))

def change(action,device):
    assert action in ("approve","revoke")
    local_admin(action, device)

def local_admin(*args, expected=0):
    # Use the same local TTY entry point as an operator and discard its output.
    master, slave = os.openpty()
    try:
        result = subprocess.run(
            ["docker", "compose", "exec", "backend", "python", "-m",
             "snr_server.infrastructure.crypto.local_admin", *map(str, args)],
            stdin=slave, stdout=slave, stderr=slave, timeout=20, check=False,
        )
        assert result.returncode == expected, f"{args[0]} did not return {expected}"
    finally:
        os.close(slave)
        os.close(master)

def fixture_cameras():
    return json.loads(admin(
        "import json; from snr_server.settings import Settings; "
        "from snr_server.infrastructure.persistence.database import Store; "
        "print(json.dumps(Store(Settings.from_env().db_path).all("
        "'SELECT id, device_identifier FROM shinigami ORDER BY id')))"))

def http(path, method="GET", payload=None, headers=None):
    headers=dict(headers or {})
    body=None
    if method!="GET":
        headers["Content-Type"]="application/json"
        body=json.dumps(payload or {}).encode()
    try:
        with urlopen(Request(BASE+path,data=body,method=method,headers=headers),timeout=20) as res:
            raw=res.read()
            return res.status,json.loads(raw) if path.startswith("/api/v1/") else raw
    except HTTPError as exc:
        return exc.code,None

def ok(path,method="GET",payload=None,headers=None):
    code,result=http(path,method,payload,headers)
    assert 200<=code<300, f"{path}: HTTP {code}"
    return result

def exchange(device,purpose):
    group="enrollment" if purpose=="enroll" else "auth"
    route="/api/v1/crypto/"+group
    challenge=ok(route+"/challenge","POST",{"device":device["device"]})
    cn=b64(bytes(range(32)))
    ctx=transcript(purpose,challenge["origin"],device["device"],challenge["challenge"],challenge["server_nonce"],cn)
    master=unb64(device["master"],32)
    body={"device":device["device"],"challenge":challenge["challenge"],"client_nonce":cn,"proof":proof(master,ctx,"client-proof")}
    answer=ok(route+("/confirm" if purpose=="enroll" else "/verify"),"POST",body)
    binding=b"VERIFIED" if purpose=="enroll" else answer["session"].encode()
    assert matches(proof(master,ctx,"server-proof",binding),answer["proof"])
    return answer,ctx

def wait(fn,seconds=90):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        try:
            v=fn()
            if v: return v
        except (URLError,OSError):
            pass
        time.sleep(1)
    raise AssertionError("Encrypted integration resource did not become ready")

def api_test():
    assert ok("/api/v1/crypto/policy")["mode"]=="REQUIRED"
    assert http("/api/v1/shinigami")[0]==403
    device=issue()
    replacement=None
    try:
        exchange(device,"enroll")
        change("approve",device["device"])
        assert http("/api/v1/crypto/auth/challenge", "POST", {"device": device["device"]})[0] == 403
        fixtures = fixture_cameras()
        ids = [row["id"] for row in fixtures]
        local_admin("init-admin", device["device"], *(arg for cid in ids for arg in ("--camera", cid)))
        row = next((row for row in fixtures if row["device_identifier"] == "testsrc2"), None)
        if row is None:
            initial, _ = exchange(device, "auth")
            local_admin("allow-once", device["device"], "create")
            row = ok("/api/v1/shinigami", "POST", {"device_identifier": "testsrc2"},
                     {"X-SNR-Device-Session": initial["session"]})
            local_admin("grant", device["device"], "--role", "admin", "--camera", row["id"])
        answer,ctx=exchange(device,"auth")
        token=answer["session"]
        master=unb64(device["master"],32)
        media_key=derive(master,ctx,"media")
        request_key=derive(master,ctx,"media-request")
        headers={"X-SNR-Device-Session":token}
        cid=row["id"]
        endpoint=ok(f"/api/v1/shinigami/{cid}/endpoints",headers=headers)[0]["url"]
        assert endpoint.startswith(PREFIX)
        camera=f"/api/v1/shinigami/{cid}"
        update={"description":"synthetic fixture"}
        assert http(camera, "PATCH", update, headers)[0]==403
        local_admin("allow-once", device["device"], "update", "--camera", cid)
        assert ok(camera, "PATCH", update, headers)["description"]==update["description"]
        assert http(camera, "PATCH", update, headers)[0]==403
        plain=f"/streams/hls/live/camera-{cid}/index.m3u8"
        assert http(plain,headers=headers)[0]==403
        assert http(endpoint,headers=headers)[0]==403
        statuses={}
        def get(path):
            rid=new_id()
            aad=media_aad(token,path,rid)
            h={**headers,"X-SNR-Media-Request":rid,"X-SNR-Media-Proof":request_proof(request_key,aad)}
            code,encrypted=http(path,headers=h)
            if code!=200:
                statuses[code]=statuses.get(code,0)+1
                return None
            assert not encrypted.startswith(b"#EXTM3U")
            clear=decrypt(media_key,encrypted,aad)
            assert http(path,headers=h)[0]==403, "Replay accepted"
            return clear
        def path_for(path,ref):
            url=urlsplit(urljoin(BASE+path,ref))
            assert url.netloc==urlsplit(BASE).netloc and url.path.startswith(PREFIX)
            return url.path
        try:
            manifest=wait(lambda:get(endpoint))
        except AssertionError:
            print("Encrypted manifest HTTP status counts:", statuses)
            raise
        assert manifest.startswith(b"#EXTM3U")
        path=endpoint
        for line in manifest.decode().splitlines():
            if line and not line.startswith("#") and line.endswith(".m3u8"):
                path=path_for(path,line)
                break
        def segment():
            p=get(path)
            if p is None: return None
            for line in p.decode().splitlines():
                if line and not line.startswith("#") and not line.endswith(".m3u8"):
                    return get(path_for(path,line))
            return None
        assert len(wait(segment))>0
        import re
        media_playlist=wait(lambda:get(path))
        init=re.search(rb'#EXT-X-MAP:URI="([^"]+)"',media_playlist)
        assert init, "fMP4 initialization segment missing"
        assert len(wait(lambda:get(path_for(path,init.group(1).decode("ascii")))))>0
        replacement=issue()
        exchange(replacement, "enroll")
        change("approve", replacement["device"])
        local_admin("recover-admin", device["device"], replacement["device"], "--camera", cid)
        assert http("/api/v1/shinigami",headers=headers)[0]==403
        assert http("/api/v1/crypto/auth/challenge", "POST", {"device": device["device"]})[0]==403
        recovered,_=exchange(replacement, "auth")
        assert [r["id"] for r in ok("/api/v1/shinigami", headers={
            "X-SNR-Device-Session": recovered["session"]})]==[cid]
        print("Authenticated encrypted manifest/segment, replay, plaintext blocking and revocation passed")
        print("Private CLI approval, one-time update and administrator recovery passed over HTTP")
    finally:
        if replacement:
            change("revoke",replacement["device"])
        change("revoke",device["device"])

def browser_test():
    stage="launch"
    device=None
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            page=browser.new_page()
            paths=[]
            page.on("request",lambda r:paths.append(urlsplit(r.url).path))
            stage="enrollment page"
            page.goto(BASE)
            page.wait_for_selector("#enrollment",state="visible",timeout=15000)
            stage="local key issuance"
            device=issue()
            stage="browser registration"
            # Use locator operations, not wait_for_function string evaluation under strict CSP.
            # Never enable unsafe-eval or expose Playwright call logs containing the payload.
            page.locator("#enroll-payload").fill(json.dumps(device))
            page.locator("#enroll-submit").click()
            page.locator("#enrollment-status").filter(has_text="Proof verified").wait_for(
                state="visible",timeout=15000)
            stage="local approval"
            change("approve",device["device"])
            cid = next(row["id"] for row in fixture_cameras() if row["device_identifier"] == "testsrc2")
            local_admin("grant", device["device"], "--role", "viewer", "--camera", cid)
            stage="browser authentication"
            page.locator("#device-auth").click()
            page.wait_for_selector("#monitor",state="visible",timeout=15000)
            stage="scoped viewer controls"
            page.locator('nav button[data-page="shinigami"]').click()
            page.locator(".camera-card").wait_for(state="visible")
            assert page.locator(".camera-card").count() == 1
            assert not page.locator("#new-camera").is_visible()
            assert not page.get_by_role("button", name="Edit", exact=True).is_visible()
            assert not page.locator('nav button[data-page="death-note"]').is_visible()
            assert not page.locator('nav button[data-page="diagnostics"]').is_visible()
            page.locator('nav button[data-page="monitor"]').click()
            stage="browser playback"
            page.locator("#camera-select option:not([value='']):not([value='0'])").first.wait_for(
                state="attached",timeout=15000)
            values=page.locator("#camera-select option").evaluate_all("xs=>xs.map(x=>x.value).filter(x=>Number(x)>0)")
            assert values
            page.select_option("#camera-select",values[0])
            page.select_option("#protocol-select","HLS")
            page.locator("#play").click()
            page.locator("#play-status").filter(has_text="Live").wait_for(state="visible",timeout=40000)
            wait(lambda:page.locator("#video").evaluate("(v)=>v.videoWidth>0&&v.currentTime>0"),seconds=40)
            assert any(x.startswith(PREFIX) and x.endswith(".m3u8") for x in paths)
            assert any(x.startswith(PREFIX) and not x.endswith(".m3u8") for x in paths)
            assert not any(x.startswith("/streams/hls/") for x in paths)
            page.locator("#stop").click()
            stage="close viewer session"
            page.locator('nav button[data-page="settings"]').click()
            assert not page.locator("#find-misa").is_visible()
            page.locator("#device-logout").click()
            page.locator("#enrollment-status").filter(has_text="Device session closed").wait_for(state="visible")
            assert page.locator(".camera-card").count() == 0
            browser.close()
            print("Chromium registration, viewer controls, session close and decoded encrypted HLS playback passed")
    except Exception as exc:
        # Never emit Playwright call logs: enrollment values may be present.
        raise SystemExit("Browser encrypted integration failed at "+stage+" ("+type(exc).__name__+")") from None
    finally:
        if device: change("revoke",device["device"])

if __name__=="__main__":
    api_test()
    browser_test()

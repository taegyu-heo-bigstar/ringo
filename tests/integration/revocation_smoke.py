"""Live two-camera revocation check against a fresh, isolated loopback stack."""
import json
import subprocess
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from traceback import extract_tb
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from snr_server.infrastructure.crypto.primitives import derive, media_aad, new_id, request_proof, unb64

import crypto_smoke as smoke


def authenticate(device):
    auth, context = smoke.exchange(device, "auth")
    key = derive(unb64(device["master"], 32), context, "media-request")
    return {"X-SNR-Device-Session": auth["session"]}, key


def signed(headers, key, path):
    rid = new_id()
    aad = media_aad(headers["X-SNR-Device-Session"], path, rid)
    return {**headers, "X-SNR-Media-Request": rid, "X-SNR-Media-Proof": request_proof(key, aad)}


@contextmanager
def publisher(creds):
    assert creds["port"] == 18554
    target = f'rtsp://{creds["username"]}:{creds["password"]}@127.0.0.1:18554/{creds["path"]}'
    command = ["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi",
               "-i", "testsrc2=size=320x240:rate=10", "-c:v", "libx264", "-preset", "ultrafast",
               "-g", "10", "-t", "180", "-f", "rtsp", "-rtsp_transport", "tcp", target]
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def publisher_snapshot():
    # Compare host-only values in memory. Do not include fingerprints in test output.
    return json.loads(smoke.admin("""
import hashlib, json
from deployment.docker.entrypoint import request
from snr_server.infrastructure.persistence.database import Store
from snr_server.settings import Settings
store = Store(Settings.from_env().db_path)
credentials = store.all('SELECT camera_id, secret_hash FROM host_publisher ORDER BY camera_id')
paths = request('http://127.0.0.1:9997/v3/paths/list')['items']
print(json.dumps({
 'credentials': [[r['camera_id'], hashlib.sha256(r['secret_hash']).hexdigest()] for r in credentials],
 'sources': {r['name']: r['source']['id'] for r in paths if r['ready'] and r['source']},
}))
"""))


def start_viewer(browser, stack, cid):
    context = browser.new_context()
    stack.callback(context.close)
    page = context.new_page()
    page.set_default_timeout(15000)
    page.goto(smoke.BASE)
    page.locator("#settings").wait_for(state="visible")
    device = smoke.issue()
    page.locator("#enroll-payload").fill(json.dumps(device))
    page.locator("#enroll-submit").click()
    page.locator("#enrollment-status").filter(has_text="Proof verified").wait_for(state="visible")
    smoke.change("approve", device["device"])
    stack.callback(smoke.change, "revoke", device["device"])
    smoke.local_admin("grant", device["device"], "--role", "viewer", "--camera", cid)
    page.locator("#device-auth").click()
    page.locator(f'#camera-select option[value="{cid}"]').wait_for(state="attached")
    assert page.locator('#camera-select option:not([value=""])').count() == 1
    assert not page.locator('nav button[data-page="death-note"]').is_visible()
    page.select_option("#camera-select", str(cid))
    segments = []

    def record(response):
        path = urlsplit(response.url).path
        name = path.rsplit("/", 1)[-1]
        if (path.startswith(f"{smoke.PREFIX}{cid}/") and name.endswith((".mp4", ".m4s"))
                and "init" not in name.lower() and response.status == 200):
            segments.append((path, response.request.timing["startTime"]))

    page.on("response", record)
    page.locator("#play").click()
    page.locator("#play-status").filter(has_text="Live").wait_for(state="visible", timeout=40000)
    smoke.wait(lambda: segments and page.locator("#video").evaluate("v=>v.videoWidth>0&&v.currentTime>0"),
               seconds=30)
    return page, device, segments


def main():
    stage = "isolated host-publisher profile"
    try:
        assert smoke.BASE == "http://127.0.0.1:8080"
        assert smoke.ok("/api/v1/crypto/policy")["mode"] == "REQUIRED"
        assert not smoke.fixture_cameras()
        assert smoke.http("/api/v1/shinigami")[0] == 403
        with ExitStack() as stack:
            admin = smoke.issue()
            smoke.exchange(admin, "enroll")
            smoke.change("approve", admin["device"])
            stack.callback(smoke.change, "revoke", admin["device"])
            smoke.local_admin("init-admin", admin["device"])
            admin_headers, _ = authenticate(admin)
            assert smoke.ok("/api/v1/system/protocols", headers=admin_headers)["host_rtsp_port"] == 18554
            cams = []
            for name in ("lost-fixture", "surviving-fixture"):
                smoke.local_admin("allow-once", admin["device"], "create")
                row = smoke.ok("/api/v1/shinigami", "POST", {
                    "name": name, "source_type": "host", "width": 320, "height": 240, "fps": 10,
                }, admin_headers)
                cams.append(row["id"])
            paths = [f"/api/v1/shinigami/{cid}" for cid in cams]
            smoke.local_admin("grant", admin["device"], "--role", "admin",
                              *(arg for cid in cams for arg in ("--camera", cid)))
            admin_headers, _ = authenticate(admin)
            publishers = []
            for cid, path in zip(cams, paths):
                smoke.local_admin("allow-once", admin["device"], "credentials", "--camera", cid)
                creds = smoke.ok(path+"/publish-credentials", "POST", headers=admin_headers)
                publishers.append(stack.enter_context(publisher(creds)))
                smoke.wait(lambda: smoke.ok(path+"/status", headers=admin_headers)["status"] == "ONLINE")
            before = [smoke.ok(path, headers=admin_headers) for path in paths]
            baseline = publisher_snapshot()
            assert len(baseline["sources"]) == len(baseline["credentials"]) == 2

            stage = "viewer authorization and simultaneous playback"
            playwright = stack.enter_context(sync_playwright())
            browser = playwright.chromium.launch(headless=True)
            stack.callback(browser.close)
            viewers = [start_viewer(browser, stack, cid) for cid in cams]
            auth = [authenticate(device) for _, device, _ in viewers]
            for index, ((headers, key), cid) in enumerate(zip(auth, cams)):
                other = cams[1-index]
                assert [row["id"] for row in smoke.ok("/api/v1/shinigami", headers=headers)] == [cid]
                assert smoke.http(f"/api/v1/shinigami/{other}", headers=headers)[0] == 403
                disallowed = f"{smoke.PREFIX}{other}/index.m3u8"
                assert smoke.http(disallowed, headers=signed(headers, key, disallowed))[0] == 403
                assert smoke.http(paths[index], "PATCH", {"description": "denied change"}, headers)[0] == 403
                for action in ("disable", "publish-credentials"):
                    assert smoke.http(paths[index]+"/"+action, "POST", {}, headers)[0] == 403
            assert smoke.http(paths[0]+"/disable", "POST", {})[0] == 403
            assert [smoke.ok(path, headers=admin_headers) for path in paths] == before
            assert publisher_snapshot() == baseline and all(p.poll() is None for p in publishers)

            stage = "revoke and reject lost device"
            _, lost, old_segments = viewers[0]
            survivor_page, _, surviving_segments = viewers[1]
            smoke.change("revoke", lost["device"])
            revoked_at = time.time() * 1000
            headers, key = auth[0]
            segment = old_segments[-1][0]
            assert smoke.http(segment, headers=signed(headers, key, segment))[0] == 403
            assert smoke.http(paths[0], headers=headers)[0] == 403
            assert smoke.http("/api/v1/crypto/auth/challenge", "POST", {"device": lost["device"]})[0] == 403
            stage = "revoked playback session history"
            history = smoke.ok(f"/api/v1/death-note?shinigami_id={cams[0]}", headers=admin_headers)
            assert any(row["status"] == "UNKNOWN" and row["termination_reason"] == "DEVICE_REVOKED" for row in history)
            assert all(row["status"] != "ACTIVE" for row in history)
            stage = "surviving browser after revocation"
            time_before = survivor_page.locator("#video").evaluate("v=>v.currentTime")
            # Enter Playwright on every poll so queued response events are dispatched.
            smoke.wait(lambda: survivor_page.locator("#video").evaluate("v=>v.currentTime") > time_before + .5 and
                       any(start >= revoked_at for _, start in surviving_segments), seconds=20)
            survivor = smoke.ok(f"/api/v1/death-note?shinigami_id={cams[1]}", headers=admin_headers)
            assert any(row["status"] == "ACTIVE" for row in survivor)
            assert publisher_snapshot() == baseline and all(p.poll() is None for p in publishers)
            print("Both cameras decoded. Fresh media, control and reauthentication denied for the revoked device.")
            print("Surviving browser downloaded new segments and advanced playback. Publisher state and credentials unchanged.")
    except Exception as error:
        # Browser errors can contain enrollment or authentication material.
        frame = extract_tb(error.__traceback__)[-1]
        raise SystemExit(f"Revocation smoke failed at {stage} "
                         f"({type(error).__name__} at {Path(frame.filename).name}:{frame.lineno})") from None


if __name__ == "__main__":
    main()

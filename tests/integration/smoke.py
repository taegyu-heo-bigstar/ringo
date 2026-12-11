"""Run only against an isolated synthetic-video Compose instance."""
import argparse
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit

OPENER = build_opener(HTTPCookieProcessor(CookieJar()))

BASE="http://127.0.0.1:8080"

def request(path, method="GET", payload=None):
    body=json.dumps(payload if payload is not None else {}).encode() if method!="GET" else None
    headers={"Content-Type":"application/json"} if body is not None else {}
    with OPENER.open(Request(BASE+path,data=body,headers=headers,method=method),timeout=15) as r:
        if path.startswith('/streams/hls/'):
            assert urlsplit(r.geturl()).path.startswith('/streams/hls/'), 'HLS redirect escaped gateway prefix'
        result=r.read()
        return json.loads(result) if path.startswith("/api/v1") else result

def wait(fn, deadline=120):
    until=time.monotonic()+deadline
    while time.monotonic()<until:
        try:
            result=fn()
            if result:
                return result
        except (OSError, HTTPError, URLError, ValueError):
            pass
        time.sleep(2)
    raise AssertionError("Service or stream did not become ready")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--persistence-only",action="store_true")
    args=parser.parse_args()
    wait(lambda:request("/api/v1/health").get("status")=="ok")
    assert b"SHINIGAMI NO RINGO" in request("/")
    assert b"PlayerController" in request("/js/controllers/player-controller.js")
    cameras=request("/api/v1/shinigami")
    if args.persistence_only:
        assert any(c["device_identifier"]=="testsrc2" for c in cameras)
        assert any(r["status"]=="CLOSED" for r in request("/api/v1/death-note"))
        print("Persisted camera and session confirmed")
        return
    assert any(d["identifier"]=="testsrc2" for d in request("/api/v1/devices/cameras"))
    row=next((c for c in cameras if c["device_identifier"]=="testsrc2"),None)
    if row is None:
        row=request("/api/v1/shinigami","POST",{"device_identifier":"testsrc2"})
    cid=row["id"]
    wait(lambda:request(f"/api/v1/shinigami/{cid}/status")["status"]=="ONLINE")
    endpoint=request(f"/api/v1/shinigami/{cid}/endpoints")[0]
    playlist=wait(lambda: (p if (p:=request(endpoint["url"])).startswith(b"#EXTM3U") else None))
    assert b"#EXT" in playlist
    def media_path(parent, child):
        url = urlsplit(urljoin(BASE + parent, child))
        assert url.netloc == urlsplit(BASE).netloc and url.path.startswith("/streams/hls/")
        return url.path + ("?" + url.query if url.query else "")
    def first_media():
        path = endpoint["url"]
        data = request(path).decode("utf-8")
        for line in data.splitlines():
            if line and not line.startswith("#") and ".m3u8" in line:
                path = media_path(path, line)
                data = request(path).decode("utf-8")
                break
        for line in data.splitlines():
            if line and not line.startswith("#") and ".m3u8" not in line:
                return request(media_path(path, line))
        return None
    assert len(wait(first_media)) > 0, "No media segment received"
    session=request("/api/v1/sessions","POST",{"shinigami_id":cid,"protocol":endpoint["protocol"]})
    sid=session["session_id"]
    assert request(f"/api/v1/sessions/{sid}/heartbeat","POST")["status"]=="ACTIVE"
    assert request(f"/api/v1/sessions/{sid}/close","POST",{"reason":"USER_STOP"})["status"]=="CLOSED"
    assert "recent" in request("/api/v1/system/faults")
    print("Synthetic publisher, HLS manifest, static modules, session and diagnostics HTTP smoke passed")

if __name__=="__main__":
    main()

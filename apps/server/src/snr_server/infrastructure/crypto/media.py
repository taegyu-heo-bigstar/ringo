"""Bounded, complete-resource HLS prototype. Fixed loopback origin only."""
import http.cookiejar
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from threading import BoundedSemaphore

ORIGIN="http://127.0.0.1:8888"
NAME=re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,159}\.(?:m3u8|mp4|m4s|ts)")
MAX_BYTES=32*1024*1024
SLOTS=BoundedSemaphore(4)

class UnsupportedMedia(ValueError):
    pass

def validate_name(name):
    if not NAME.fullmatch(name):
        raise UnsupportedMedia("Unsupported HLS resource")
    return name

def validate_playlist(data):
    text=data.decode("utf-8")
    if not text.startswith("#EXTM3U"):
        raise UnsupportedMedia("Invalid playlist")
    for line in text.splitlines():
        if line.startswith(("#EXT-X-PART:", "#EXT-X-PRELOAD-HINT:", "#EXT-X-SERVER-CONTROL:",
                            "#EXT-X-SKIP:", "#EXT-X-BYTERANGE:", "#EXT-X-KEY:", "#EXT-X-SESSION-KEY:",
                            "#EXT-X-DEFINE:", "#EXT-X-CONTENT-STEERING:")):
            raise UnsupportedMedia("Unsupported HLS feature")
        if line and not line.startswith("#"):
            validate_name(line)
        if "URI=" in line:
            uris=re.findall(r'URI="([^"]+)"',line)
            if not uris or line.count("URI=")!=len(uris):
                raise UnsupportedMedia("Unsupported playlist URI")
            for uri in uris:
                validate_name(uri)
    return data

class LocalRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, prefix):
        self.prefix=prefix

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed=urlsplit(newurl)
        if (parsed.scheme!="http" or parsed.netloc!="127.0.0.1:8888"
                or not parsed.path.startswith(self.prefix) or parsed.fragment
                or parsed.query not in ("","cookieCheck=1")):
            raise UnsupportedMedia("Upstream redirect rejected")
        validate_name(parsed.path[len(self.prefix):])
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch_resource(cid,name,cdn_secret):
    # Only the configured loopback MediaMTX sees this credential. No client query
    # or authentication header is forwarded. CDN mode avoids viewer-session URLs.
    if not re.fullmatch(r"[0-9a-f]{64}",cdn_secret):
        raise UnsupportedMedia("Internal HLS credential missing or invalid")
    validate_name(name)
    prefix=f"/live/camera-{cid}/"
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),LocalRedirect(prefix))
    if not SLOTS.acquire(blocking=False):
        raise OSError("Media capacity reached")
    try:
        request=urllib.request.Request(ORIGIN+prefix+name,
            headers={"Authorization":"Bearer "+cdn_secret})
        with opener.open(request,timeout=10) as response:
            if response.status!=200:
                raise OSError("Upstream media unavailable")
            data=response.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:
                raise UnsupportedMedia("Media unit too large")
        if name.endswith(".m3u8"):
            validate_playlist(data)
        return data
    finally:
        SLOTS.release()

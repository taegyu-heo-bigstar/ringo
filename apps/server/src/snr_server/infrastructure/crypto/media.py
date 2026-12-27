"""Bounded, complete-resource HLS prototype. Fixed loopback origin only."""
import http.cookiejar
from http.client import HTTPConnection
import re
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit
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

def read_media_body(response):
    length = response.getheader("Content-Length")
    data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise UnsupportedMedia("Media unit too large")
    if length is not None and (not length.isdecimal() or int(length) != len(data)):
        raise OSError("Incomplete upstream media response")
    if not data and response.status in (200, 206):
        raise OSError("Empty upstream media response")
    return data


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
            data = read_media_body(response)
        if name.endswith(".m3u8"):
            validate_playlist(data)
        return data
    finally:
        SLOTS.release()


def fetch_local_hls(cid, name, query, headers, method):
    """Fetch one bounded HLS response for the isolated compatibility profile."""
    validate_name(name)
    prefix = f"/live/camera-{cid}/"
    if not re.fullmatch(r"[A-Za-z0-9._~%=&+-]{0,1024}", query):
        raise UnsupportedMedia("Invalid HLS query")
    path = prefix + name + ("?" + query if query else "")
    upstream_headers = {k: headers[k] for k in ("cookie", "range") if k in headers}
    if not SLOTS.acquire(blocking=False):
        raise OSError("Media capacity reached")
    conn = HTTPConnection("127.0.0.1", 8888, timeout=15)
    try:
        conn.request(method, path, headers=upstream_headers)
        with conn.getresponse() as response:
            fields = [(k.lower(), v) for k, v in response.getheaders() if k.lower() in
                      {"content-type", "content-range", "accept-ranges", "set-cookie"}]
            if response.status in (301, 302, 303, 307, 308):
                redirect = response.getheader("Location")
                if not redirect:
                    raise UnsupportedMedia("Upstream redirect missing location")
                target = urlsplit(urljoin(ORIGIN + path, redirect))
                if (target.scheme != "http" or target.netloc != "127.0.0.1:8888"
                        or not target.path.startswith(prefix) or target.fragment
                        or not re.fullmatch(r"[A-Za-z0-9._~%=&+-]{0,1024}", target.query)):
                    raise UnsupportedMedia("Upstream redirect rejected")
                validate_name(target.path[len(prefix):])
                location = "/streams/hls" + target.path + ("?" + target.query if target.query else "")
                fields.append(("location", location))
                return response.status, fields, b""
            data = b"" if method == "HEAD" or response.status in (204, 304) else read_media_body(response)
            if method == "HEAD" and (length := response.getheader("Content-Length")) and length.isdecimal():
                fields.append(("content-length", length))
            return response.status, fields, data
    finally:
        conn.close()
        SLOTS.release()

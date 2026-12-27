"""Exercise HLS response framing against a loopback HTTP server."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from snr_server.infrastructure.crypto import media
from test_backend import client, summon


@pytest.fixture
def upstream(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            headers, body = self.server.reply
            if headers is None:
                return  # Close before sending the HTTP status line.
            self.send_response(200)
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setattr(media, "HTTPConnection",
                            lambda _host, _port, timeout: HTTPConnection(*server.server_address, timeout=timeout))
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("headers,body", [
    (None, b""),
    ({"Transfer-Encoding": "chunked"}, b"7\r\nabc"),
    ({"Content-Length": "7"}, b"abc"),
    ({"Content-Length": "0"}, b""),
])
def test_hls_transport_failure_allows_next_request(client, upstream, headers, body):
    summon(client)
    upstream.reply = headers, body
    path = "/streams/hls/live/camera-1/segment.m4s"
    response = client.get(path)
    upstream.reply = {"Content-Length": "3"}, b"abc"
    retry = client.get(path)
    assert response.status_code == 503
    assert response.json() == {"detail": "Media unavailable"}
    assert retry.status_code == 200
    assert retry.content == b"abc"


@pytest.mark.parametrize("headers,body", [
    ({"Content-Length": "3"}, b"abc"),
    ({"Transfer-Encoding": "chunked"}, b"3\r\nabc\r\n0\r\n\r\n"),
])
def test_complete_hls_body_is_forwarded(client, upstream, headers, body):
    summon(client)
    upstream.reply = headers, body
    response = client.get("/streams/hls/live/camera-1/segment.m4s")
    assert response.status_code == 200
    assert response.content == b"abc"


def test_head_allows_empty_body_and_preserves_length(client, upstream):
    summon(client)
    upstream.reply = {"Content-Length": "3"}, b""
    response = client.head("/streams/hls/live/camera-1/segment.m4s")
    assert response.status_code == 200
    assert response.headers["Content-Length"] == "3"
    assert response.content == b""

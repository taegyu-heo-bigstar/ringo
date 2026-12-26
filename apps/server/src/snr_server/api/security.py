import asyncio
import logging
import re
import sqlite3
from fastapi import Request
from fastapi.responses import JSONResponse
from ..domain.identity import allowed_origin
from ..domain.errors import ApplicationError

logger = logging.getLogger(__name__)

# These routes still require the remote owner and the usual origin checks.
_BOOTSTRAP = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/crypto/policy"),
    ("POST", "/api/v1/crypto/enrollment/challenge"),
    ("POST", "/api/v1/crypto/enrollment/confirm"),
    ("POST", "/api/v1/crypto/auth/challenge"),
    ("POST", "/api/v1/crypto/auth/verify"),
}
_GATEWAY_ACCESS = ("GET", "/internal/access")
_PUBLISHER_AUTH = ("POST", "/internal/rtsp-auth")
_STRIPPED_HEADERS = {
    "tailscale-user-login", "tailscale-user-name", "tailscale-user-profile-pic",
    "x-snr-forwarded-ip",
}
_SINGLE_HEADERS = {
    "x-snr-user", "x-snr-device-session", "x-snr-media-request", "x-snr-media-proof",
}
_DEVICE_ROUTES = {
    ("GET", "/api/v1/access"),
    ("GET", "/api/v1/version"),
    ("GET", "/api/v1/system/protocols"),
    ("GET", "/api/v1/shinigami"),
    ("POST", "/api/v1/sessions"),
    ("POST", "/api/v1/crypto/auth/close"),
    ("POST", "/api/v1/system/faults/client"),
}
_ADMIN_ROUTES = {
    ("GET", "/api/v1/devices/cameras"),
    ("GET", "/api/v1/system/status"),
    ("GET", "/api/v1/system/faults"),
    ("GET", "/api/v1/system/crypto/status"),
    ("GET", "/api/v1/death-note"),
    ("POST", "/api/v1/system/discovery"),
}
_ID = r"[1-9][0-9]{0,18}"
_CAMERA = re.compile(rf"/api/v1/shinigami/({_ID})(?:/(status|endpoints|enable|disable|publish-credentials))?")
_MEDIA = re.compile(rf"/streams/secure/live/camera-({_ID})/[^/]+")


def _authorize(session, access, method, path):
    route = (method, path)
    if route in _DEVICE_ROUTES:
        return
    if method == "POST" and re.fullmatch(r"/api/v1/sessions/[^/]+/(heartbeat|close)", path):
        return
    if method == "GET" and (media := _MEDIA.fullmatch(path)):
        session.grant.require_camera(int(media[1]))
        return
    if route == ("POST", "/api/v1/shinigami"):
        access.consume(session, "create", None)
        return
    if camera := _CAMERA.fullmatch(path):
        cid, tail = int(camera[1]), camera[2]
        session.grant.require_camera(cid)
        if method == "GET" and tail in (None, "status", "endpoints"):
            return
        if method == "PATCH" and tail is None:
            access.consume(session, "update", cid)
            return
        if method == "POST" and tail in ("enable", "disable", "publish-credentials"):
            access.consume(session, "credentials" if tail == "publish-credentials" else tail, cid)
            return
    detail_history = method == "GET" and re.fullmatch(rf"/api/v1/death-note/{_ID}", path)
    if session.grant.role == "admin" and (route in _ADMIN_ROUTES or detail_history):
        return
    raise ApplicationError(403, "Device access denied")


def _trusted_transport(request, settings):
    # With --no-proxy-headers Uvicorn 0.34.2 sets both addresses explicitly to
    # None on AF_UNIX. The private socket's directory controls which proxy can connect.
    if settings.local_dev:
        return request.client is not None and request.client.host in {"127.0.0.1", "::1"}
    scope = request.scope
    return "client" in scope and "server" in scope and scope["client"] is None and scope["server"] is None


def _ambiguous(headers, name):
    values = headers.getlist(name)
    return len(values) > 1 or (len(values) == 1 and "," in values[0])


def install_security(app, settings, faults, crypto):
    def reject(code, detail, status=403):
        faults.event(code)
        return JSONResponse({"detail": detail}, status, headers={"Cache-Control": "no-store"})

    @app.exception_handler(ApplicationError)
    async def application_error(request, exc):
        return JSONResponse({"detail":exc.detail}, status_code=exc.status_code,
                            headers={"Cache-Control":"no-store"})

    @app.middleware("http")
    async def security(request: Request, call_next):
        if not _trusted_transport(request, settings):
            return reject("SEC_ACCESS_DENIED", "Direct access denied")
        headers = request.headers
        if (any(name in headers for name in _STRIPPED_HEADERS)
                or any(_ambiguous(headers, name) for name in _SINGLE_HEADERS)):
            return reject("SEC_ACCESS_DENIED", "Access denied")

        path = request.scope["path"]
        route = (request.method, path)
        gateway_access = route == _GATEWAY_ACCESS
        media_auth = route == _PUBLISHER_AUTH and settings.host_rtsp_port > 0
        if path.startswith("/internal/") and not (gateway_access or media_auth):
            return reject("SEC_ACCESS_DENIED", "Access denied")
        if len(headers.getlist("x-snr-uri")) != (1 if gateway_access else 0):
            return reject("SEC_ACCESS_DENIED", "Access denied")
        if media_auth:
            # Only the dedicated MediaMTX callback proxy reaches this route.
            if "x-snr-user" in headers:
                return reject("SEC_ACCESS_DENIED", "Access denied")
        elif not settings.local_dev and headers.get("x-snr-user") != settings.owner_login:
            return reject("SEC_ACCESS_DENIED", "Access denied")
        if (_ambiguous(headers, "origin") or _ambiguous(headers, "sec-fetch-site")
                or not allowed_origin(request, settings)):
            return reject("SEC_ORIGIN_DENIED", "Origin denied")
        if settings.crypto_mode == "OFF" and not settings.local_dev:
            return reject("SEC_ACCESS_DENIED", "Device authentication required")
        if request.method in {"POST", "PATCH", "PUT"} and not request.headers.get(
                "content-type", "").split(";")[0].strip().lower() == "application/json":
            return reject("CFG_INVALID_VALUE", "JSON required", 415)
        if settings.crypto_mode == "REQUIRED" and route not in _BOOTSTRAP and not gateway_access and not media_auth:
            try:
                session = await asyncio.to_thread(crypto.require, headers.get("x-snr-device-session"))
                await asyncio.to_thread(_authorize, session, crypto.access, request.method, path)
            except ApplicationError as exc:
                return await application_error(request, exc)
            except sqlite3.Error as exc:
                return await database_error(request, exc)
            request.state.crypto_device = session.device
            request.state.device_grant = session.grant
            request.state.device_session = session
        response = await call_next(request)
        if response.status_code in (409, 422) and path.startswith("/api/v1/shinigami"):
            faults.event("CFG_CONFLICT" if response.status_code == 409 else "CFG_INVALID_VALUE")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(sqlite3.Error)
    async def database_error(request, exc):
        code = getattr(exc, "sqlite_errorcode", 0) or 0
        primary = code & 255
        name = ("DB_CORRUPTED" if primary in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)
                else "DB_LOCKED" if primary in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
                else "DB_OPERATION_FAILED")
        faults.event(name)
        logger.error("SQLite operation failed: %s", name)
        return JSONResponse({"detail": "Database unavailable", "code": name}, 503,
                            headers={"Cache-Control":"no-store"})


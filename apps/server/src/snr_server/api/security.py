import asyncio
import logging
import sqlite3
from fastapi import Request
from fastapi.responses import JSONResponse
from ..domain.identity import allowed_origin
from ..domain.errors import ApplicationError

logger = logging.getLogger(__name__)

def install_security(app, settings, faults, crypto):
    @app.exception_handler(ApplicationError)
    async def application_error(request, exc):
        return JSONResponse({"detail":exc.detail}, status_code=exc.status_code,
                            headers={"Cache-Control":"no-store"})

    @app.middleware("http")
    async def security(request: Request, call_next):
        # Uvicorn must be started with --no-proxy-headers and bound to loopback.
        host = request.client.host if request.client else ""
        if host not in {"127.0.0.1", "::1", "testclient"}:
            faults.event("SEC_ACCESS_DENIED")
            return JSONResponse({"detail": "Direct access denied"}, 403)
        media_auth = (settings.host_rtsp_port and request.method == "POST"
                      and request.url.path == "/internal/rtsp-auth")
        if not media_auth and not settings.local_dev and request.headers.get("x-snr-user") != settings.owner_login:
            faults.event("SEC_ACCESS_DENIED")
            return JSONResponse({"detail": "Access denied"}, 403)
        if not allowed_origin(request, settings):
            faults.event("SEC_ORIGIN_DENIED")
            return JSONResponse({"detail": "Origin denied"}, 403)
        if request.method in {"POST", "PATCH", "PUT"} and not request.headers.get(
                "content-type", "").split(";")[0].strip().lower() == "application/json":
            faults.event("CFG_INVALID_VALUE")
            return JSONResponse({"detail": "JSON required"}, 415)
        if settings.crypto_mode == "REQUIRED" and not media_auth:
            path = request.url.path
            bootstrap = {"/api/v1/health","/api/v1/crypto/policy","/api/v1/crypto/enrollment/challenge",
                         "/api/v1/crypto/enrollment/confirm","/api/v1/crypto/auth/challenge","/api/v1/crypto/auth/verify",
                         "/internal/access"}
            if path not in bootstrap:
                try:
                    session=await asyncio.to_thread(crypto.require,request.headers.get("x-snr-device-session"))
                except ApplicationError as exc:
                    return JSONResponse({"detail":exc.detail},status_code=exc.status_code,
                                        headers={"Cache-Control":"no-store"})
                request.state.crypto_device=session.device
        response = await call_next(request)
        if response.status_code in (409, 422) and request.url.path.startswith("/api/v1/shinigami"):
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


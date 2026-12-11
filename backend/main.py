"""Single-process control plane for Shinigami no Ringo."""
import asyncio
import ipaddress
import logging
import re
import sqlite3
import threading
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .capture import CaptureManager
from .database import Store, utcnow
from .settings import Settings
from .faults import FaultManager, CLIENT_CODES
from .supervisor import Supervisor

logger = logging.getLogger(__name__)
DEFAULT_NAMES = ("ryuk", "rem", "shinigami-dai-o", "sidoh", "gelus", "midora")
CAMERA_FIELDS = ("name", "device_identifier", "description", "width", "height", "fps",
                 "codec", "bitrate_kbps", "gop_size", "enabled")
STREAM_FIELDS = ("device_identifier", "width", "height", "fps", "codec",
                 "bitrate_kbps", "gop_size", "enabled")
Protocol = Literal["HLS", "LL-HLS", "WebRTC"]
Status = Literal["ACTIVE", "CLOSED", "TIMEOUT", "ERROR", "UNKNOWN"]

class CameraInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,31}$")
    device_identifier: str = Field(min_length=1, max_length=1024)
    description: str | None = Field(default=None, max_length=1000)
    width: int = Field(default=1280, ge=2, le=7680)
    height: int = Field(default=720, ge=2, le=4320)
    fps: int = Field(default=30, ge=1, le=120)
    codec: Literal["h264"] = "h264"
    bitrate_kbps: int | None = Field(default=2000, gt=0, le=100000)
    gop_size: int | None = Field(default=None, gt=0, le=1200)
    enabled: bool = True

    @field_validator("width", "height")
    @classmethod
    def even_dimensions(cls, value):
        if value % 2:
            raise ValueError("H.264 yuv420p requires even dimensions")
        return value

class SessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shinigami_id: int = Field(gt=0)
    protocol: Protocol

class CloseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["USER_STOP", "CAMERA_SWITCH", "PROTOCOL_SWITCH",
                    "PAGE_EXIT", "PLAYBACK_ERROR"] = "USER_STOP"

class ClientFaultInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=64)
    camera_id: int | None = Field(default=None, gt=0)

def fail(status, message):
    raise HTTPException(status_code=status, detail=message)

def choose_name(names):
    names = set(names)
    for name in DEFAULT_NAMES:
        if name not in names:
            return name
    n = 1
    while f"shinigami-{n:02d}" in names:
        n += 1
    return f"shinigami-{n:02d}"

def request_identity(request, settings):
    user = None if settings.local_dev else request.headers.get("x-snr-user")
    ip = None
    if settings.trust_forwarded_ip and not settings.local_dev:
        raw = request.headers.get("x-snr-forwarded-ip", "")
        try:
            addr = ipaddress.ip_address(raw.strip())
            networks = (ipaddress.ip_network("100.64.0.0/10"),
                        ipaddress.ip_network("fd7a:115c:a1e0::/48"))
            if any(addr in net for net in networks):
                ip = str(addr)
        except ValueError:
            pass
    return user, ip

def allowed_origin(request, settings):
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") == "cross-site":
        return False
    if origin is None:
        return True
    if settings.local_dev:
        return origin in {"http://127.0.0.1:8080", "http://localhost:8080",
                          "http://127.0.0.1:8000", "http://localhost:8000"}
    return origin == settings.public_origin

def present_session(row):
    row = dict(row)
    end = row["ended_at"] or row["last_seen_at"] or row["started_at"]
    row["duration_seconds"] = max(0, (datetime.fromisoformat(end) -
                                        datetime.fromisoformat(row["started_at"])).total_seconds())
    row["end_time_estimated"] = row["status"] in {"TIMEOUT", "UNKNOWN"}
    return row

def create_app(settings=None, capture=None):
    settings = settings or Settings.from_env()
    store = Store(settings.db_path)
    capture = capture or CaptureManager(settings.log_dir, settings.ffmpeg, settings.allow_test_source)
    control_lock = threading.RLock()
    faults = FaultManager(settings.log_dir)
    supervisor = Supervisor(store, capture, faults, control_lock, settings.db_path.parent)
    protocols = [settings.hls_protocol] + (["WebRTC"] if settings.webrtc else [])

    def camera(cid):
        row = store.one("SELECT * FROM shinigami WHERE id=?", (cid,))
        if row is None:
            fail(404, "Shinigami not found")
        return row

    def device(identifier):
        match = next((d for d in capture.devices() if d["identifier"] == identifier), None)
        if match is None:
            fail(422, "Camera device is not available")
        return match

    def camera_view(row):
        return {**row, "enabled": bool(row["enabled"]), "status": capture.status(row)}

    def find_session(sid, request):
        row = store.one("SELECT * FROM death_note WHERE session_id=?", (sid,))
        if row is None:
            fail(404, "Session not found")
        user, ip = request_identity(request, settings)
        if row["user_identity"] != user or (row["ip_address"] and row["ip_address"] != ip):
            faults.event("SEC_SESSION_OWNER_MISMATCH")
            fail(403, "Session owner mismatch")
        return row

    def expire():
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=settings.timeout_seconds)
                  ).isoformat(timespec="microseconds")
        count = store.expire(cutoff)
        if count:
            faults.event("SES_HEARTBEAT_TIMEOUT", count=count)

    async def expiration_loop():
        while True:
            await asyncio.sleep(settings.heartbeat_seconds)
            try:
                await asyncio.to_thread(expire)
            except sqlite3.Error:
                faults.event("SES_RECORD_FAILED")
                logger.exception("Session expiration failed")

    async def supervision_loop(stop):
        while not stop.is_set():
            try:
                await asyncio.to_thread(supervisor.tick)
            except (OSError, sqlite3.Error, RuntimeError):
                faults.event("DEP_SUPERVISION_FAILED")
                logger.exception("Supervision failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=5)
            except asyncio.TimeoutError:
                pass

    @asynccontextmanager
    async def lifespan(app):
        faults.open()
        try:
            settings.validate()
        except ValueError:
            faults.event("CFG_INVALID_VALUE")
            faults.close()
            raise
        try:
            store.initialize()
        except sqlite3.Error:
            faults.event("DB_OPERATION_FAILED")
            faults.close()
            raise
        store.finish_open("HOST_RESTART")
        for row in store.all("SELECT * FROM shinigami WHERE enabled=1"):
            await asyncio.to_thread(capture.start, row)
        task = asyncio.create_task(expiration_loop())
        stop = asyncio.Event()
        monitor = asyncio.create_task(supervision_loop(stop)) if isinstance(capture, CaptureManager) else None
        try:
            yield
        finally:
            stop.set()
            if monitor:
                await monitor
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            try:
                await asyncio.to_thread(capture.stop_all)
            finally:
                try:
                    store.finish_open("HOST_SHUTDOWN")
                finally:
                    faults.close()

    app = FastAPI(title="Shinigami no Ringo", version="0.0.1",
                  docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.state.faults = faults
    app.state.supervisor = supervisor

    @app.middleware("http")
    async def security(request: Request, call_next):
        # Uvicorn must be started with --no-proxy-headers and bound to loopback.
        host = request.client.host if request.client else ""
        if host not in {"127.0.0.1", "::1", "testclient"}:
            faults.event("SEC_ACCESS_DENIED")
            return JSONResponse({"detail": "Direct access denied"}, 403)
        if not settings.local_dev and request.headers.get("x-snr-user") != settings.owner_login:
            faults.event("SEC_ACCESS_DENIED")
            return JSONResponse({"detail": "Access denied"}, 403)
        if not allowed_origin(request, settings):
            faults.event("SEC_ORIGIN_DENIED")
            return JSONResponse({"detail": "Origin denied"}, 403)
        if request.method in {"POST", "PATCH", "PUT"} and not request.headers.get(
                "content-type", "").split(";")[0].strip().lower() == "application/json":
            faults.event("CFG_INVALID_VALUE")
            return JSONResponse({"detail": "JSON required"}, 415)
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

    @app.get("/api/v1/system/status")
    def system_status():
        snapshot = supervisor.snapshot()
        snapshot.update({"version":"0.0.1", "active_sessions": store.one(
            "SELECT COUNT(*) AS n FROM death_note WHERE status='ACTIVE'")["n"],
            "protocols": protocols, "faults": faults.snapshot(20)})
        return snapshot

    @app.get("/api/v1/system/faults")
    def list_faults(limit: int = Query(100, ge=1, le=500)):
        return faults.snapshot(limit)

    @app.post("/api/v1/system/faults/client", status_code=202)
    def client_fault(body: ClientFaultInput):
        if body.code not in CLIENT_CODES:
            fail(422, "Unsupported client fault code")
        if body.camera_id is not None:
            camera(body.camera_id)
        faults.event(body.code, body.camera_id, source="client_report")
        return {"accepted": True}

    @app.get("/internal/access", include_in_schema=False)
    def access(request: Request):
        uri = request.headers.get("x-snr-uri", "")
        if uri.startswith("/streams/"):
            path = urlsplit(uri).path
            match = re.fullmatch(r"/streams/(hls|webrtc)/live/camera-([1-9][0-9]*)(/.*)?", path)
            if not match:
                faults.event("SEC_MEDIA_DENIED")
                fail(403, "Invalid media path")
            kind, cid, suffix = match.groups()
            row = store.one("SELECT enabled FROM shinigami WHERE id=?", (int(cid),))
            if not row or not row["enabled"]:
                faults.event("SEC_MEDIA_DENIED")
                fail(403, "Camera disabled or unavailable")
            if kind == "webrtc" and (not settings.webrtc or not re.fullmatch(
                    r"/whep(?:/[A-Za-z0-9_-]+)?", suffix or "")):
                faults.event("SEC_MEDIA_DENIED")
                fail(403, "WebRTC endpoint unavailable")
        return Response(status_code=204)

    @app.get("/api/v1/health")
    def health():
        store.one("SELECT 1")
        return {"status": "ok", "version": "0.0.1"}

    @app.get("/api/v1/devices/cameras")
    def devices():
        return capture.devices()

    @app.get("/api/v1/system/protocols")
    def supported_protocols():
        return {"protocols": protocols, "heartbeat_seconds": settings.heartbeat_seconds}

    @app.get("/api/v1/shinigami")
    def list_shinigami():
        return [camera_view(row) for row in store.all("SELECT * FROM shinigami ORDER BY id")]

    @app.post("/api/v1/shinigami", status_code=201)
    def summon(body: CameraInput):
        with control_lock:
            dev = device(body.device_identifier)
            try:
                with store.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    names = [r[0] for r in db.execute("SELECT name FROM shinigami")]
                    data = body.model_dump()
                    data["name"] = body.name or choose_name(names)
                    now = utcnow()
                    cur = db.execute("""INSERT INTO shinigami
                        (name,device_identifier,device_path,stream_path,description,width,height,
                         fps,codec,bitrate_kbps,gop_size,enabled,created_at,updated_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (data["name"],data["device_identifier"],dev["path"],"pending-"+uuid.uuid4().hex,
                         data["description"],data["width"],data["height"],data["fps"],data["codec"],
                         data["bitrate_kbps"],data["gop_size"],int(data["enabled"]),now,now))
                    cid = cur.lastrowid
                    db.execute("UPDATE shinigami SET stream_path=? WHERE id=?", (f"live/camera-{cid}",cid))
            except sqlite3.IntegrityError:
                fail(409, "Camera name or device already registered")
            row = camera(cid)
            if row["enabled"]:
                capture.start(row)
            return camera_view(row)

    @app.get("/api/v1/shinigami/{cid}")
    def detail(cid: int):
        return camera_view(camera(cid))

    def update_camera(cid, updates):
        with control_lock:
            old = camera(cid)
            if not updates or set(updates) - set(CAMERA_FIELDS):
                fail(422, "Unknown or missing update fields")
            values = {key: old[key] for key in CAMERA_FIELDS}
            values.update(updates)
            if values["name"] is None:
                fail(422, "Name is required")
            try:
                new = CameraInput.model_validate(values).model_dump()
            except ValidationError:
                fail(422, "Invalid camera settings")
            path = old["device_path"]
            if new["device_identifier"] != old["device_identifier"]:
                path = device(new["device_identifier"])["path"]
            changed = any(new[k] != old[k] for k in STREAM_FIELDS)
            try:
                store.execute("""UPDATE shinigami SET name=?,device_identifier=?,device_path=?,
                    description=?,width=?,height=?,fps=?,codec=?,bitrate_kbps=?,gop_size=?,enabled=?,
                    updated_at=? WHERE id=?""",
                    (new["name"],new["device_identifier"],path,new["description"],new["width"],
                     new["height"],new["fps"],new["codec"],new["bitrate_kbps"],new["gop_size"],
                     int(new["enabled"]),utcnow(),cid))
            except sqlite3.IntegrityError:
                fail(409, "Camera name or device already registered")
            row = camera(cid)
            if changed:
                supervisor.reset(cid)
                store.finish_open("CAMERA_CONFIG_CHANGED", camera_id=cid)
                if row["enabled"]:
                    capture.start(row)
                else:
                    capture.stop(cid)
            return camera_view(row)

    @app.patch("/api/v1/shinigami/{cid}")
    def patch(cid: int, body: dict):
        return update_camera(cid, body)

    @app.post("/api/v1/shinigami/{cid}/enable")
    def enable(cid: int):
        with control_lock:
            supervisor.reset(cid)
            result = update_camera(cid, {"enabled": True})
            if result["status"] in {"ERROR", "OFFLINE"}:
                capture.start(camera(cid))
                result = camera_view(camera(cid))
            return result

    @app.post("/api/v1/shinigami/{cid}/disable")
    def disable(cid: int):
        return update_camera(cid, {"enabled": False})

    @app.get("/api/v1/shinigami/{cid}/status")
    def status(cid: int):
        return {"id": cid, "status": capture.status(camera(cid))}

    @app.get("/api/v1/shinigami/{cid}/endpoints")
    def endpoints(cid: int):
        row = camera(cid)
        if not row["enabled"]:
            fail(409, "Camera is disabled")
        path = row["stream_path"]
        items = [{"protocol": settings.hls_protocol, "url": f"/streams/hls/{path}/index.m3u8"}]
        if settings.webrtc:
            items.append({"protocol": "WebRTC", "url": f"/streams/webrtc/{path}/whep"})
        return items

    @app.post("/api/v1/sessions", status_code=201)
    def create_session(body: SessionInput, request: Request):
        with control_lock:
            row = camera(body.shinigami_id)
            if not row["enabled"] or body.protocol not in protocols:
                fail(409, "Stream unavailable")
            user, ip = request_identity(request, settings)
            sid = str(uuid.uuid4())
            now = utcnow()
            store.execute("""INSERT INTO death_note
                (shinigami_id,session_id,ip_address,user_identity,protocol,started_at,last_seen_at,status)
                VALUES(?,?,?,?,?,?,?,'ACTIVE')""",
                (row["id"],sid,ip,user,body.protocol,now,now))
            return {"session_id": sid, "heartbeat_seconds": settings.heartbeat_seconds}

    @app.post("/api/v1/sessions/{sid}/heartbeat")
    def heartbeat(sid: str, request: Request):
        expire()
        row = find_session(sid, request)
        if row["status"] != "ACTIVE":
            fail(409, "Session already closed")
        changed = store.execute("""UPDATE death_note SET last_seen_at=?
            WHERE session_id=? AND status='ACTIVE'""", (utcnow(),sid))
        if not changed:
            fail(409, "Session already closed")
        return {"status": "ACTIVE"}

    @app.post("/api/v1/sessions/{sid}/close")
    def close(sid: str, body: CloseInput, request: Request):
        find_session(sid, request)
        status = "ERROR" if body.reason == "PLAYBACK_ERROR" else "CLOSED"
        changed = store.execute("""UPDATE death_note SET status=?,ended_at=?,cause_of_death='Heart Attack',
            termination_reason=? WHERE session_id=? AND status='ACTIVE'""",
            (status,utcnow(),body.reason,sid))
        if changed and status == "ERROR":
            faults.event("PLY_PLAYBACK_FAILED", find_session(sid, request)["shinigami_id"], source="session")
        return present_session(find_session(sid, request))

    @app.get("/api/v1/death-note")
    def history(shinigami_id: int | None = None, ip_address: str | None = None,
                protocol: Protocol | None = None, status: Status | None = None,
                started_from: datetime | None = None, started_to: datetime | None = None,
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
        expire()
        conditions, params = [], []
        for key, value in (("shinigami_id",shinigami_id),("ip_address",ip_address),
                           ("protocol",protocol),("status",status)):
            if value is not None:
                conditions.append("d."+key+"=?")
                params.append(value)
        for value, op in ((started_from,">="),(started_to,"<=")):
            if value is not None:
                if value.tzinfo is None:
                    fail(422, "Date filters must include a timezone")
                conditions.append("d.started_at"+op+"?")
                params.append(value.astimezone(timezone.utc).isoformat(timespec="microseconds"))
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        rows = store.all("SELECT d.*,s.name AS shinigami_name FROM death_note d "
                         "JOIN shinigami s ON s.id=d.shinigami_id"+where+
                         " ORDER BY d.started_at DESC,d.id DESC LIMIT ? OFFSET ?",
                         (*params,limit,offset))
        return [present_session(row) for row in rows]

    @app.get("/api/v1/death-note/{rid}")
    def history_detail(rid: int):
        expire()
        row = store.one("""SELECT d.*,s.name AS shinigami_name FROM death_note d
            JOIN shinigami s ON s.id=d.shinigami_id WHERE d.id=?""", (rid,))
        if not row:
            fail(404, "Record not found")
        return present_session(row)

    return app

app = create_app()

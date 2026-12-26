from ..version import VERSION, metadata
from ..discovery import discover
from fastapi import APIRouter, Query, Request, Response
from urllib.parse import urlsplit
import re
from ..domain.errors import fail
from ..domain.schemas import ClientFaultInput, MediaAuthInput
from ..infrastructure.faults import CLIENT_CODES
from ..infrastructure.crypto.media import UnsupportedMedia, validate_name
from ..application.device_access import camera_scope, require_camera

def camera_router(cameras):
    router = APIRouter()
    router.add_api_route("/api/v1/shinigami", cameras.list_shinigami, methods=["GET"])
    router.add_api_route("/api/v1/shinigami", cameras.summon, methods=["POST"], status_code=201)
    router.add_api_route("/api/v1/shinigami/{cid}", cameras.detail, methods=["GET"])
    router.add_api_route("/api/v1/shinigami/{cid}", cameras.patch, methods=["PATCH"])
    router.add_api_route("/api/v1/shinigami/{cid}/enable", cameras.enable, methods=["POST"])
    router.add_api_route("/api/v1/shinigami/{cid}/disable", cameras.disable, methods=["POST"])
    router.add_api_route("/api/v1/shinigami/{cid}/status", cameras.status, methods=["GET"])
    router.add_api_route("/api/v1/shinigami/{cid}/endpoints", cameras.endpoints, methods=["GET"])
    router.add_api_route("/api/v1/shinigami/{cid}/publish-credentials", cameras.publish_credentials, methods=["POST"])

    @router.post("/internal/rtsp-auth", include_in_schema=False)
    def rtsp_auth(body: MediaAuthInput):
        return Response(status_code=204 if cameras.authorize_rtsp(body) else 403)

    return router

def session_router(sessions):
    router = APIRouter()

    router.add_api_route("/api/v1/sessions", sessions.create_session, methods=["POST"], status_code=201)
    router.add_api_route("/api/v1/sessions/{sid}/heartbeat", sessions.heartbeat, methods=["POST"])
    router.add_api_route("/api/v1/sessions/{sid}/close", sessions.close, methods=["POST"])
    router.add_api_route("/api/v1/death-note", sessions.history, methods=["GET"])
    router.add_api_route("/api/v1/death-note/{rid}", sessions.history_detail, methods=["GET"])
    return router

def system_router(store, capture, settings, supervisor, faults, protocols, cameras):
    router = APIRouter()
    @router.post("/api/v1/system/discovery")
    def find_misa():
        return discover("misa")

    @router.get("/api/v1/system/status")
    def system_status(request: Request):
        grant = camera_scope(request)
        snapshot = supervisor.snapshot()
        counts = store.all("""SELECT shinigami_id, COUNT(*) AS n FROM death_note
            WHERE status='ACTIVE' GROUP BY shinigami_id""")
        if grant is not None:
            snapshot["recovery"] = {cid: details for cid, details in snapshot["recovery"].items()
                                    if grant.can_view(int(cid))}
        snapshot.update({"version": VERSION, "active_sessions": sum(
            row["n"] for row in counts if grant is None or grant.can_view(row["shinigami_id"])),
            "protocols": protocols, "faults": faults.snapshot(20, grant)})
        return snapshot

    @router.get("/api/v1/system/faults")
    def list_faults(request: Request, limit: int = Query(100, ge=1, le=500)):
        return faults.snapshot(limit, camera_scope(request))

    @router.post("/api/v1/system/faults/client", status_code=202)
    def client_fault(body: ClientFaultInput, request: Request):
        if body.code not in CLIENT_CODES:
            fail(422, "Unsupported client fault code")
        if body.camera_id is not None:
            require_camera(camera_scope(request), body.camera_id)
            cameras.camera(body.camera_id)
        faults.event(body.code, body.camera_id, source="client_report")
        return {"accepted": True}

    @router.get("/internal/access", include_in_schema=False)
    def access(request: Request):
        uri = request.headers.get("x-snr-uri", "")
        if not uri.startswith("/") or uri.startswith("//") or any(ord(c) < 32 for c in uri):
            fail(403,"Non-canonical gateway path")
        raw_path=urlsplit(uri).path
        if "%" in raw_path or "\\" in raw_path or "//" in raw_path or any(x in (".","..") for x in raw_path.split("/")):
            fail(403,"Non-canonical gateway path")
        if raw_path.startswith("/streams/"):
            if settings.crypto_mode != "OFF" or not settings.local_dev:
                faults.event("CRY_DOWNGRADE_REJECTED")
                fail(403, "Plain media disabled")
            match = re.fullmatch(r"/streams/(hls|webrtc)/live/camera-([1-9][0-9]{0,18})(/.*)?",
                                 raw_path)
            if not match:
                faults.event("SEC_MEDIA_DENIED")
                fail(403, "Invalid media path")
            kind, cid, suffix = match.groups()
            cameras.playable(int(cid))
            if kind == "hls":
                try:
                    validate_name((suffix or "")[1:])
                except UnsupportedMedia:
                    fail(403, "Invalid HLS resource")
            if kind == "webrtc" and (not settings.webrtc or not re.fullmatch(
                    r"/whep(?:/[A-Za-z0-9_-]+)?", suffix or "")):
                faults.event("SEC_MEDIA_DENIED")
                fail(403, "WebRTC endpoint unavailable")
        return Response(status_code=204)

    @router.get("/api/v1/health")
    def health():
        store.one("SELECT 1")
        return {"status": "ok", "version": VERSION}

    @router.get("/api/v1/version")
    def version():
        return metadata("backend")

    @router.get("/api/v1/devices/cameras")
    def devices(request: Request):
        grant = camera_scope(request)
        devices = capture.devices()
        if grant is None:
            return devices
        hidden = {row["device_identifier"] for row in store.all("SELECT id,device_identifier FROM shinigami")
                  if not grant.can_view(row["id"])}
        return [device for device in devices if device["identifier"] not in hidden]

    @router.get("/api/v1/access")
    def current_access(request: Request):
        grant = camera_scope(request)
        return {"role": grant.role if grant is not None else "local"}

    @router.get("/api/v1/system/protocols")
    def supported_protocols():
        return {"protocols": protocols, "heartbeat_seconds": settings.heartbeat_seconds,
                "host_rtsp_port": settings.host_rtsp_port}

    return router

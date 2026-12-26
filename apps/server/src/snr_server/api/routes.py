from ..version import VERSION, metadata
from ..discovery import discover
from fastapi import APIRouter, Query, Request, Response
from urllib.parse import urlsplit
import re
from ..domain.errors import fail
from ..domain.schemas import ClientFaultInput, MediaAuthInput
from ..infrastructure.faults import CLIENT_CODES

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
    def system_status():
        snapshot = supervisor.snapshot()
        snapshot.update({"version":VERSION, "active_sessions": store.one(
            "SELECT COUNT(*) AS n FROM death_note WHERE status='ACTIVE'")["n"],
            "protocols": protocols, "faults": faults.snapshot(20)})
        return snapshot

    @router.get("/api/v1/system/faults")
    def list_faults(limit: int = Query(100, ge=1, le=500)):
        return faults.snapshot(limit)

    @router.post("/api/v1/system/faults/client", status_code=202)
    def client_fault(body: ClientFaultInput, request: Request):
        if body.code not in CLIENT_CODES:
            fail(422, "Unsupported client fault code")
        if body.camera_id is not None:
            grant = getattr(request.state, "device_grant", None)
            if grant:
                grant.require_camera(body.camera_id)
            cameras.camera(body.camera_id)
        faults.event(body.code, body.camera_id, source="client_report")
        return {"accepted": True}

    @router.get("/internal/access", include_in_schema=False)
    def access(request: Request):
        uri = request.headers.get("x-snr-uri", "")
        raw_path=urlsplit(uri).path
        if not uri.startswith("/") or uri.startswith("//") or "%" in raw_path or "\\" in raw_path or "//" in raw_path or any(x in (".","..") for x in raw_path.split("/")):
            fail(403,"Non-canonical gateway path")
        if settings.crypto_mode=="REQUIRED" and raw_path.startswith("/streams/"):
            faults.event("CRY_DOWNGRADE_REJECTED")
            fail(403,"Plain media disabled")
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

    @router.get("/api/v1/health")
    def health():
        store.one("SELECT 1")
        return {"status": "ok", "version": VERSION}

    @router.get("/api/v1/version")
    def version():
        return metadata("backend")

    @router.get("/api/v1/devices/cameras")
    def devices():
        return capture.devices()

    @router.get("/api/v1/system/protocols")
    def supported_protocols():
        return {"protocols": protocols, "heartbeat_seconds": settings.heartbeat_seconds,
                "host_rtsp_port": settings.host_rtsp_port}

    return router

import logging
import sqlite3
import uuid
import hashlib
import hmac
import secrets
import re
from datetime import datetime, timedelta, timezone
from fastapi import Query, Request
from pydantic import ValidationError
from ..domain.models import CAMERA_FIELDS, STREAM_FIELDS, choose_name, present_session
from ..domain.schemas import CameraInput, SessionInput, CloseInput, Protocol, Status
from ..domain.errors import fail
from ..infrastructure.persistence.database import utcnow
from types import SimpleNamespace
from .device_access import camera_scope, require_camera

def camera_service(store, capture, settings, supervisor, control_lock):
    def camera(cid):
        row = store.one("SELECT * FROM shinigami WHERE id=?", (cid,))
        if row is None:
            fail(404, "Shinigami not found")
        return row

    def playable(cid, grant=None):
        if not 0 < cid <= 2**63-1:
            fail(403, "Camera disabled or unavailable")
        require_camera(grant, cid)
        row = store.one("SELECT enabled FROM shinigami WHERE id=?", (cid,))
        if not row or not row["enabled"]:
            fail(403, "Camera disabled or unavailable")

    def device(identifier):
        match = next((d for d in capture.devices() if d["identifier"] == identifier), None)
        if match is None:
            fail(422, "Camera device is not available")
        return match

    def camera_view(row):
        return {**row, "enabled": bool(row["enabled"]), "status": capture.status(row)}

    def list_shinigami(request: Request):
        grant = camera_scope(request)
        rows = store.all("SELECT * FROM shinigami ORDER BY id")
        return [camera_view(row) for row in rows if grant is None or grant.can_view(row["id"])]

    def summon(body: CameraInput):
        with control_lock:
            if body.source_type == "host":
                if not settings.host_rtsp_port:
                    fail(409, "Windows host camera ingress is disabled")
                if body.device_identifier is not None:
                    fail(422, "Select the Windows device in the host publisher")
                identifier, path = "host:" + uuid.uuid4().hex, None
            else:
                identifier = body.device_identifier
                path = device(identifier)["path"]
            try:
                with store.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    names = [r[0] for r in db.execute("SELECT name FROM shinigami")]
                    data = body.model_dump()
                    data["name"] = body.name or choose_name(names)
                    now = utcnow()
                    cur = db.execute("""INSERT INTO shinigami
                        (name,device_identifier,device_path,stream_path,description,width,height,
                         fps,codec,bitrate_kbps,gop_size,enabled,created_at,updated_at,source_type)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (data["name"],identifier,path,"pending-"+uuid.uuid4().hex,
                         data["description"],data["width"],data["height"],data["fps"],data["codec"],
                         data["bitrate_kbps"],data["gop_size"],int(data["enabled"]),now,now,body.source_type))
                    cid = cur.lastrowid
                    db.execute("UPDATE shinigami SET stream_path=? WHERE id=?", (f"live/camera-{cid}",cid))
            except sqlite3.IntegrityError:
                fail(409, "Camera name or device already registered")
            row = camera(cid)
            if row["enabled"] and row["source_type"] == "device":
                capture.start(row)
            return camera_view(row)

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
                new = CameraInput.model_validate({**values, "source_type": old["source_type"]}).model_dump()
            except ValidationError:
                fail(422, "Invalid camera settings")
            path = old["device_path"]
            if new["device_identifier"] != old["device_identifier"]:
                if old["source_type"] == "host":
                    fail(422, "Select the Windows device in the host publisher")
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
                if row["source_type"] == "host":
                    if old["enabled"] and not row["enabled"]:
                        capture.disconnect_publisher(row)
                elif row["enabled"]:
                    capture.start(row)
                else:
                    capture.stop(cid)
            return camera_view(row)

    def patch(cid: int, body: dict):
        return update_camera(cid, body)

    def enable(cid: int):
        with control_lock:
            supervisor.reset(cid)
            result = update_camera(cid, {"enabled": True})
            if result["source_type"] == "device" and result["status"] in {"ERROR", "OFFLINE"}:
                capture.start(camera(cid))
                result = camera_view(camera(cid))
            return result

    def disable(cid: int):
        return update_camera(cid, {"enabled": False})

    def status(cid: int):
        return {"id": cid, "status": capture.status(camera(cid))}

    def publish_credentials(cid: int):
        with control_lock:
            row = camera(cid)
            if not settings.host_rtsp_port or row["source_type"] != "host":
                fail(409, "Windows host camera ingress is unavailable for this camera")
            password = secrets.token_urlsafe(32)
            store.execute("""INSERT INTO host_publisher(camera_id,secret_hash) VALUES (?,?)
                ON CONFLICT(camera_id) DO UPDATE SET secret_hash=excluded.secret_hash""",
                (cid, hashlib.sha256(password.encode()).digest()))
            capture.disconnect_publisher(row)
            return {"username": f"camera-{cid}", "password": password,
                    "port": settings.host_rtsp_port, "path": row["stream_path"],
                    **{key: row[key] for key in ("width", "height", "fps", "bitrate_kbps", "gop_size")}}

    def authorize_rtsp(body):
        if not settings.host_rtsp_port:
            return False
        local = body.ip in {"127.0.0.1", "::1"}
        match = re.fullmatch(r"live/camera-([1-9][0-9]{0,18})", body.path)
        if not match or int(match[1]) > 2**63 - 1:
            return False
        if body.action == "read":
            # HLS is fetched on namespace loopback by the authenticated gateway.
            # The host-publisher RTSP port is for publishing only.
            return local and body.protocol == "hls"
        if body.action != "publish" or body.protocol != "rtsp":
            return False
        row = store.one("""SELECT source_type, enabled, secret_hash FROM shinigami
            LEFT JOIN host_publisher ON camera_id=id WHERE stream_path=?""", (body.path,))
        if not row or not row["enabled"]:
            return False
        if row["source_type"] == "device":
            return local
        return (body.user == f"camera-{match[1]}" and row["secret_hash"] is not None
                and hmac.compare_digest(row["secret_hash"], hashlib.sha256(body.password.encode()).digest()))

    def endpoints(cid: int):
        row = camera(cid)
        if not row["enabled"]:
            fail(409, "Camera is disabled")
        path = row["stream_path"]
        if settings.crypto_mode=="REQUIRED":
            return [{"protocol":"HLS","url":f"/streams/secure/{path}/index.m3u8","encryption_profile":"SNR-HLS-GCM-1"}]
        items = [{"protocol": settings.hls_protocol, "url": f"/streams/hls/{path}/index.m3u8"}]
        if settings.webrtc:
            items.append({"protocol": "WebRTC", "url": f"/streams/webrtc/{path}/whep"})
        return items

    return SimpleNamespace(camera=camera, playable=playable, device=device, camera_view=camera_view,
        list_shinigami=list_shinigami, summon=summon, detail=detail, patch=patch,
        enable=enable, disable=disable, status=status, endpoints=endpoints,
        publish_credentials=publish_credentials, authorize_rtsp=authorize_rtsp)

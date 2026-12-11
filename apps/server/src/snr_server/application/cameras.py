import logging
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import Query, Request
from pydantic import ValidationError
from ..domain.models import CAMERA_FIELDS, STREAM_FIELDS, choose_name, present_session
from ..domain.schemas import CameraInput, SessionInput, CloseInput, Protocol, Status
from ..domain.errors import fail
from ..infrastructure.persistence.database import utcnow
from types import SimpleNamespace

def camera_service(store, capture, settings, supervisor, control_lock):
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

    def list_shinigami():
        return [camera_view(row) for row in store.all("SELECT * FROM shinigami ORDER BY id")]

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

    def patch(cid: int, body: dict):
        return update_camera(cid, body)

    def enable(cid: int):
        with control_lock:
            supervisor.reset(cid)
            result = update_camera(cid, {"enabled": True})
            if result["status"] in {"ERROR", "OFFLINE"}:
                capture.start(camera(cid))
                result = camera_view(camera(cid))
            return result

    def disable(cid: int):
        return update_camera(cid, {"enabled": False})

    def status(cid: int):
        return {"id": cid, "status": capture.status(camera(cid))}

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

    return SimpleNamespace(camera=camera, device=device, camera_view=camera_view,
        list_shinigami=list_shinigami, summon=summon, detail=detail, patch=patch,
        enable=enable, disable=disable, status=status, endpoints=endpoints)

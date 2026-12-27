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

from ..domain.identity import request_identity
from .device_access import camera_scope, require_camera

def session_service(store, settings, faults, control_lock, protocols, cameras, access):
    camera = cameras.camera
    def find_session(sid, request):
        row = store.one("SELECT * FROM death_note WHERE session_id=?", (sid,))
        if row is None:
            fail(404, "Session not found")
        user, ip = request_identity(request, settings)
        if (row["user_identity"] != user or (row["ip_address"] and row["ip_address"] != ip)
                or row.get("device_id") != getattr(request.state,"crypto_device",None)):
            faults.event("SEC_SESSION_OWNER_MISMATCH")
            fail(403, "Session owner mismatch")
        require_camera(camera_scope(request), row["shinigami_id"])
        return row

    def expire():
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=settings.timeout_seconds)
                  ).isoformat(timespec="microseconds")
        count = store.expire(cutoff)
        if count:
            faults.event("SES_HEARTBEAT_TIMEOUT", count=count)

    def create_session(body: SessionInput, request: Request):
        require_camera(camera_scope(request), body.shinigami_id)
        with control_lock:
            row = camera(body.shinigami_id)
            if not row["enabled"] or body.protocol not in protocols:
                fail(409, "Stream unavailable")
            user, ip = request_identity(request, settings)
            sid = str(uuid.uuid4())
            now = utcnow()
            actor = getattr(request.state, "device_session", None)
            with store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if actor is not None:
                    # Serialize creation against host-side revocation. An admitted
                    # request must never create an active row after that device is closed.
                    access.require_playable(actor, row["id"], db)
                db.execute("""INSERT INTO death_note
                    (shinigami_id,session_id,ip_address,user_identity,protocol,started_at,last_seen_at,device_id,encryption_profile,status)
                    VALUES(?,?,?,?,?,?,?,?,?,'ACTIVE')""",
                    (row["id"],sid,ip,user,body.protocol,now,now,getattr(request.state,"crypto_device",None),
                     "SNR-HLS-GCM-1" if settings.crypto_mode=="REQUIRED" else None))
            return {"session_id": sid, "heartbeat_seconds": settings.heartbeat_seconds}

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

    def close(sid: str, body: CloseInput, request: Request):
        find_session(sid, request)
        status = "ERROR" if body.reason == "PLAYBACK_ERROR" else "CLOSED"
        changed = store.execute("""UPDATE death_note SET status=?,ended_at=?,cause_of_death='Heart Attack',
            termination_reason=? WHERE session_id=? AND status='ACTIVE'""",
            (status,utcnow(),body.reason,sid))
        if changed and status == "ERROR":
            faults.event("PLY_PLAYBACK_FAILED", find_session(sid, request)["shinigami_id"], source="session")
        return present_session(find_session(sid, request))

    def history(request: Request, shinigami_id: int | None = Query(None, gt=0, le=2**63-1),
                ip_address: str | None = None,
                protocol: Protocol | None = None, status: Status | None = None,
                started_from: datetime | None = None, started_to: datetime | None = None,
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=2**63-1)):
        expire()
        scope = camera_scope(request)
        conditions, params = [], []
        if scope is not None:
            if not scope.cameras:
                return []
            conditions.append("d.shinigami_id IN (" + ",".join("?" for _ in scope.cameras) + ")")
            params.extend(sorted(scope.cameras))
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

    def history_detail(rid: int, request: Request):
        expire()
        if not 0 < rid <= 2**63-1:
            fail(404, "Record not found")
        row = store.one("""SELECT d.*,s.name AS shinigami_name FROM death_note d
            JOIN shinigami s ON s.id=d.shinigami_id WHERE d.id=?""", (rid,))
        scope = camera_scope(request)
        if not row or (scope is not None and not scope.can_view(row["shinigami_id"])):
            fail(404, "Record not found")
        return present_session(row)

    return SimpleNamespace(expire=expire, create_session=create_session, heartbeat=heartbeat,
        close=close, history=history, history_detail=history_detail)

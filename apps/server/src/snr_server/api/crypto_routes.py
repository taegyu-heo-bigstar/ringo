"""Experimental device-auth and encrypted HLS endpoints; no HTTP key issuance."""
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, ConfigDict
from http.client import HTTPException
from ..domain.errors import fail
from ..infrastructure.crypto.media import fetch_resource, fetch_local_hls, validate_name, UnsupportedMedia
from ..application.device_access import camera_scope

class ChallengeInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    device: str=Field(pattern=r"^[0-9a-f]{32}$")

class ProofInput(ChallengeInput):
    challenge: str=Field(pattern=r"^[0-9a-f]{32}$")
    client_nonce: str=Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    proof: str=Field(pattern=r"^[A-Za-z0-9_-]{43}$")

def crypto_router(crypto,cameras):
    router=APIRouter()

    def enabled():
        if crypto.settings.crypto_mode!="REQUIRED":
            fail(409,"Experimental encryption is disabled")

    @router.get("/api/v1/crypto/policy")
    def policy():
        return crypto.policy()

    @router.post("/api/v1/crypto/enrollment/challenge")
    def enroll_challenge(body:ChallengeInput):
        enabled()
        return crypto.challenge("enroll",body.device)

    @router.post("/api/v1/crypto/enrollment/confirm")
    def enroll_confirm(body:ProofInput):
        enabled()
        return crypto.verify("enroll",body.device,body.challenge,body.client_nonce,body.proof)

    @router.post("/api/v1/crypto/auth/challenge")
    def auth_challenge(body:ChallengeInput):
        enabled()
        return crypto.challenge("auth",body.device)

    @router.post("/api/v1/crypto/auth/verify")
    def auth_verify(body:ProofInput):
        enabled()
        return crypto.verify("auth",body.device,body.challenge,body.client_nonce,body.proof)

    @router.post("/api/v1/crypto/auth/close")
    def auth_close(request:Request):
        enabled()
        crypto.close(request.headers.get("x-snr-device-session"))
        return {"closed":True}

    @router.get("/api/v1/system/crypto/status")
    def crypto_status():
        return crypto.status()

    @router.api_route("/streams/hls/live/camera-{cid}/{name}", methods=["GET", "HEAD"], include_in_schema=False)
    def local_hls(cid: int, name: str, request: Request):
        if crypto.settings.crypto_mode != "OFF" or not crypto.settings.local_dev:
            fail(403, "Plain media disabled")
        if request.url.path != f"/streams/hls/live/camera-{cid}/{name}":
            fail(403, "Non-canonical media path")
        cameras.playable(cid)
        try:
            status, headers, data = fetch_local_hls(cid, name, request.url.query, request.headers, request.method)
        except UnsupportedMedia:
            fail(403, "Unsupported media resource")
        except (OSError, ValueError, HTTPException):
            fail(503, "Media unavailable")
        cameras.playable(cid)
        result = Response(data, status_code=status)
        for key, value in headers:
            if key == "set-cookie":
                result.headers.append(key, value)
            else:
                result.headers[key] = value
        return result

    @router.get("/streams/secure/live/camera-{cid}/{name}",include_in_schema=False)
    def media(cid:int,name:str,request:Request):
        enabled()
        if cid<1 or request.url.query or request.headers.get("range"):
            fail(403,"Unsupported media request")
        try:
            validate_name(name)
        except UnsupportedMedia:
            fail(403,"Unsupported media resource")
        cameras.playable(cid, camera_scope(request))
        path=f"/streams/secure/live/camera-{cid}/{name}"
        if request.url.path!=path:
            fail(403,"Non-canonical media path")
        session,counter,aad=crypto.begin_media(request.headers.get("x-snr-device-session"),
                    path,request.headers.get("x-snr-media-request",""),
                    request.headers.get("x-snr-media-proof",""))
        try:
            data=fetch_resource(cid,name,crypto.settings.hls_cdn_secret)
        except UnsupportedMedia:
            crypto.deny("CRY_MEDIA_UNSUPPORTED","Unsupported upstream media profile",503)
        except (OSError, ValueError, HTTPException):
            crypto.faults.event("STR_NOT_READY",camera_id=cid)
            fail(503,"Media unavailable")
        envelope=crypto.seal(session,counter,data,aad)
        # Check both the current grant and camera state after fetching and sealing.
        current = crypto.require(session.token)
        crypto.access.require_playable(current, cid)
        return Response(envelope,media_type="application/octet-stream",headers={"Cache-Control":"no-store"})

    return router

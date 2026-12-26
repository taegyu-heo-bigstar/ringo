"""Single-worker experimental device authentication and media session lifecycle."""
import secrets
import threading
import time
from dataclasses import dataclass, field
from ..domain.errors import fail
from ..infrastructure.crypto.primitives import (
    PROFILE, MAX_UNITS, b64, unb64, new_id, transcript, proof, matches, derive,
    media_aad, request_proof, encrypt)
from ..infrastructure.crypto.key_store import KeyStore
from .device_access import DeviceGrant

@dataclass
class Session:
    device: str
    key_id: str
    token: str
    media_key: bytes
    request_key: bytes
    expires: float
    grant: DeviceGrant
    counter: int = 0
    seen: set = field(default_factory=set)

class CryptoService:
    def __init__(self, settings, faults, access):
        self.settings=settings
        self.faults=faults
        self.access=access
        self.keys=KeyStore(settings.key_store_path)
        self.challenges={}
        self.sessions={}
        self.lock=threading.RLock()
        self.origin=settings.public_origin or "http://127.0.0.1:8080"

    def policy(self):
        return {"mode":self.settings.crypto_mode,"profile":PROFILE if self.settings.crypto_mode=="REQUIRED" else None,
                "experimental":True,"pqc_status":"UNKNOWN"}

    def deny(self, code, message="Device authentication failed", status=403):
        self.faults.event(code)
        fail(status,message)

    def _purge(self):
        now=time.monotonic()
        self.challenges={k:v for k,v in self.challenges.items() if v["expires"]>now}
        self.sessions={k:v for k,v in self.sessions.items() if v.expires>now}

    def _get(self, device):
        try:
            return self.keys.get(device)
        except (OSError,ValueError,KeyError,TypeError):
            self.deny("CRY_KEY_STORE_UNAVAILABLE","Key store unavailable",503)

    def challenge(self, purpose, device):
        with self.lock:
            self._purge()
            if purpose == "auth" and self.access.is_revoked(device):
                self.deny("SEC_DEVICE_AUTH_FAILED")
            row=self._get(device)
            state="PENDING" if purpose=="enroll" else "ACTIVE"
            if not row or row["state"]!=state or row.get("origin")!=self.origin:
                self.deny("SEC_DEVICE_AUTH_FAILED")
            if purpose == "auth" and not self.access.grant_for(device, row["key_id"]):
                self.deny("SEC_DEVICE_AUTH_FAILED")
            if len(self.challenges)>=128 or sum(c["device"]==device for c in self.challenges.values())>=4:
                self.deny("SEC_DEVICE_AUTH_FAILED","Too many pending challenges",429)
            cid=new_id()
            nonce=b64(secrets.token_bytes(32))
            self.challenges[cid]={"device":device,"key_id":row["key_id"],"purpose":purpose,
                                  "server_nonce":nonce,"expires":time.monotonic()+60}
            return {"challenge":cid,"server_nonce":nonce,"origin":self.origin,"profile":PROFILE}

    def verify(self,purpose,device,cid,client_nonce,supplied):
        with self.lock:
            self._purge()
            challenge=self.challenges.pop(cid,None)
            if not challenge or challenge["device"]!=device or challenge["purpose"]!=purpose:
                self.deny("ENR_REQUEST_EXPIRED" if purpose=="enroll" else "SEC_DEVICE_AUTH_FAILED")
            if purpose == "auth" and self.access.is_revoked(device):
                self.deny("SEC_DEVICE_AUTH_FAILED")
            row=self._get(device)
            if not row or row["state"]!=("PENDING" if purpose=="enroll" else "ACTIVE") or row["key_id"]!=challenge["key_id"]:
                self.deny("SEC_DEVICE_AUTH_FAILED")
            try:
                ctx=transcript(purpose,self.origin,device,cid,challenge["server_nonce"],client_nonce)
                master=unb64(row["master"],32)
                valid=matches(proof(master,ctx,"client-proof"),supplied)
            except ValueError:
                valid=False
            if not valid:
                self.deny("ENR_PROOF_FAILED" if purpose=="enroll" else "SEC_DEVICE_AUTH_FAILED")
            if purpose=="enroll":
                try:
                    verified=self.keys.verify_enrollment(device,row["key_id"])
                except (OSError,ValueError):
                    self.deny("CRY_KEY_STORE_UNAVAILABLE","Key store unavailable",503)
                if not verified:
                    self.deny("ENR_REQUEST_REPLAYED")
                return {"state":"VERIFIED","proof":proof(master,ctx,"server-proof",b"VERIFIED")}
            if len(self.sessions)>=16:
                self.deny("SEC_DEVICE_AUTH_FAILED","Session capacity reached",429)
            grant = self.access.grant_for(device, row["key_id"])
            if not grant:
                self.deny("SEC_DEVICE_AUTH_FAILED")
            token=b64(secrets.token_bytes(32))
            self.sessions[token]=Session(device,row["key_id"],token,derive(master,ctx,"media"),
                                        derive(master,ctx,"media-request"),time.monotonic()+1800,grant)
            return {"session":token,"expires_in":1800,"proof":proof(master,ctx,"server-proof",token.encode("ascii"))}

    def require(self, token):
        with self.lock:
            self._purge()
            session=self.sessions.get(token or "")
            if not session:
                self.deny("SEC_DEVICE_AUTH_FAILED","Device session required")
            grant = self.access.grant_for(session.device, session.key_id)
            if grant != session.grant:
                self.sessions.pop(session.token, None)
                self.deny("SEC_DEVICE_REVOKED" if grant is None else "SEC_DEVICE_AUTH_FAILED",
                          "Device access changed. Authenticate again")
            row=self._get(session.device)
            if not row or row["state"]!="ACTIVE" or row["key_id"]!=session.key_id:
                self.sessions.pop(session.token,None)
                self.deny("SEC_DEVICE_REVOKED")
            return session

    def close(self, token):
        with self.lock:
            self.sessions.pop(token or "",None)

    def begin_media(self,token,path,request_id,supplied):
        with self.lock:
            session=self.require(token)
            try: aad=media_aad(token,path,request_id)
            except ValueError: self.deny("CRY_INTEGRITY_FAILURE")
            if not matches(request_proof(session.request_key,aad),supplied):
                self.deny("CRY_INTEGRITY_FAILURE")
            if request_id in session.seen:
                self.deny("CRY_REPLAY_DETECTED")
            # Bound memory and key use. All requests consume a counter even if upstream fails.
            if session.counter>=MAX_UNITS:
                self.close(token)
                self.deny("CRY_NONCE_EXHAUSTED")
            session.seen.add(request_id)
            counter=session.counter
            session.counter+=1
            return session,counter,aad

    def seal(self,session,counter,data,aad):
        with self.lock:
            if self.require(session.token) is not session:
                self.deny("SEC_DEVICE_AUTH_FAILED")
            return encrypt(session.media_key,counter,data,aad)

    def sweep(self,store):
        with self.lock:
            self._purge()
            rows=store.all("SELECT DISTINCT device_id FROM death_note WHERE status='ACTIVE' AND device_id IS NOT NULL")
            try:
                active = {}
                for row in self.keys.list():
                    if row["state"] == "ACTIVE":
                        grant = self.access.grant_for(row["device"], row["key_id"])
                        if grant:
                            active[row["device"]] = (row["key_id"], grant)
            except (OSError,ValueError,KeyError):
                self.faults.event("CRY_KEY_STORE_UNAVAILABLE")
                return
            self.sessions = {k: v for k, v in self.sessions.items() if active.get(v.device) == (v.key_id, v.grant)}
            self.challenges = {k: v for k, v in self.challenges.items() if
                               v["purpose"] == "enroll" or v["device"] in active}
            for row in rows:
                if row["device_id"] not in active:
                    store.execute("""UPDATE death_note SET status='UNKNOWN',ended_at=COALESCE(last_seen_at,started_at),
                        cause_of_death='Heart Attack',termination_reason='DEVICE_REVOKED' WHERE status='ACTIVE' AND device_id=?""",
                        (row["device_id"],))

    def status(self):
        with self.lock:
            self._purge()
            return {**self.policy(),"authenticated_sessions":len(self.sessions)}

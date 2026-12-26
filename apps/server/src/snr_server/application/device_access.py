"""Local role assignment and camera access for authenticated devices."""
import secrets
import time
from dataclasses import dataclass

from ..domain.errors import fail

ACTIONS = ("create", "update", "enable", "disable", "credentials")
APPROVAL_SECONDS = 60


@dataclass(frozen=True)
class DeviceGrant:
    revision: str
    role: str
    cameras: frozenset[int]

    def require_camera(self, cid):
        if not self.can_view(cid):
            fail(403, "Camera access denied")

    def can_view(self, cid):
        return cid in self.cameras


def camera_scope(request):
    """Return the authenticated grant, or the scope of isolated OFF mode."""
    return getattr(request.state, "device_grant", None)


def require_camera(grant, cid):
    if grant is not None:
        grant.require_camera(cid)


class DeviceAccess:
    def __init__(self, store):
        self.store = store

    def grant_for(self, device, key_id):
        rows = self.store.all("""SELECT role, revision, camera_id FROM device_access
            LEFT JOIN device_camera USING (device_id)
            WHERE device_id=? AND key_id=? AND revoked=0""", (device, key_id))
        if rows:
            return DeviceGrant(rows[0]["revision"], rows[0]["role"],
                               frozenset(r["camera_id"] for r in rows if r["camera_id"] is not None))
        return None

    def is_revoked(self, device):
        return self.store.one("SELECT 1 FROM device_access WHERE device_id=? AND revoked=1", (device,)) is not None

    def require_playable(self, session, cid, db=None):
        # Read grant revision, camera assignment and active state in one SQLite snapshot.
        query = """SELECT 1 FROM device_access AS a
            JOIN device_camera AS dc ON dc.device_id=a.device_id
            JOIN shinigami AS c ON c.id=dc.camera_id
            WHERE a.device_id=? AND a.key_id=? AND a.revision=? AND a.revoked=0
              AND c.id=? AND c.enabled=1"""
        params = (session.device, session.key_id, session.grant.revision, cid)
        allowed = self.store.one(query, params) if db is None else db.execute(query, params).fetchone()
        if not allowed:
            fail(403, "Camera disabled or unavailable")

    def _replace(self, db, key, role, cameras):
        if key["state"] != "ACTIVE":
            raise ValueError("Approve the verified device first")
        device = key["device"]
        previous = db.execute("SELECT revoked, key_id FROM device_access WHERE device_id=?", (device,)).fetchone()
        if previous and (previous["revoked"] or previous["key_id"] != key["key_id"]):
            raise ValueError("Register a new device")
        for cid in cameras:
            if not db.execute("SELECT 1 FROM shinigami WHERE id=?", (cid,)).fetchone():
                raise ValueError("Unknown camera")
        db.execute("""INSERT INTO device_access(device_id,key_id,role,revision) VALUES (?,?,?,?)
            ON CONFLICT(device_id) DO UPDATE SET role=excluded.role, revision=excluded.revision""",
            (device, key["key_id"], role, secrets.token_hex(16)))
        db.execute("DELETE FROM device_action WHERE device_id=?", (device,))
        db.execute("DELETE FROM device_camera WHERE device_id=?", (device,))
        db.executemany("INSERT INTO device_camera(device_id,camera_id) VALUES (?,?)",
                       [(device, cid) for cid in sorted(set(cameras))])

    def initialize_admin(self, key, cameras):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM device_access WHERE role='admin'").fetchone():
                raise ValueError("Administrator already designated. Use recover-admin for a lost device")
            self._replace(db, key, "admin", cameras)

    def _revoke(self, db, device):
        db.execute("UPDATE device_access SET revoked=1, revision=? WHERE device_id=?",
                   (secrets.token_hex(16), device))
        db.execute("DELETE FROM device_action WHERE device_id=?", (device,))
        db.execute("DELETE FROM device_camera WHERE device_id=?", (device,))
        return db.execute("""UPDATE death_note SET status='UNKNOWN',
            ended_at=COALESCE(last_seen_at,started_at), cause_of_death='Heart Attack',
            termination_reason='DEVICE_REVOKED' WHERE device_id=? AND status='ACTIVE'""", (device,)).rowcount

    def revoke(self, key):
        return self.revoke_device(key["device"], key["key_id"])

    def revoke_device(self, device, key_id=None):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            # Record the denial even for an older device without a role.
            if key_id is not None:
                db.execute("""INSERT INTO device_access(device_id,key_id,role,revoked,revision)
                    VALUES (?,?,'viewer',1,?) ON CONFLICT(device_id) DO NOTHING""",
                    (device, key_id, secrets.token_hex(16)))
            elif not db.execute("SELECT 1 FROM device_access WHERE device_id=?", (device,)).fetchone():
                raise ValueError("Unknown device")
            return self._revoke(db, device)

    def recover_admin(self, lost, key, cameras):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT role FROM device_access WHERE device_id=?", (lost,)).fetchone()
            if not old or old["role"] != "admin" or lost == key["device"]:
                raise ValueError("Identify the lost administrator and a different approved device")
            self._revoke(db, lost)
            if db.execute("SELECT 1 FROM device_access WHERE role='admin' AND revoked=0").fetchone():
                raise ValueError("A different administrator is active")
            self._replace(db, key, "admin", cameras)

    def grant(self, key, role, cameras):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT role FROM device_access WHERE device_id=?", (key["device"],)).fetchone()
            if role == "admin" and (not current or current["role"] != "admin"):
                raise ValueError("Use init-admin or recover-admin to designate an administrator")
            if role == "viewer" and current and current["role"] == "admin":
                raise ValueError("Use recover-admin to replace the administrator")
            self._replace(db, key, role, cameras)

    def allow_once(self, key, action, cid):
        if (action == "create") != (cid is None):
            raise ValueError("Specify a camera for update, enable, disable or credentials")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            admin = db.execute("""SELECT 1 FROM device_access
                WHERE device_id=? AND key_id=? AND role='admin' AND revoked=0""",
                (key["device"], key["key_id"])).fetchone()
            if key["state"] != "ACTIVE" or not admin:
                raise ValueError("An active administrator is required")
            if cid is not None and not db.execute("""SELECT 1 FROM device_camera
                WHERE device_id=? AND camera_id=?""", (key["device"], cid)).fetchone():
                raise ValueError("Camera access must be assigned first")
            db.execute("""INSERT INTO device_action(device_id,action,camera_id,expires_at)
                VALUES (?,?,?,?) ON CONFLICT(device_id) DO UPDATE SET
                action=excluded.action,camera_id=excluded.camera_id,expires_at=excluded.expires_at""",
                (key["device"], action, cid, int(time.time()) + APPROVAL_SECONDS))

    def consume(self, session, action, cid):
        count = self.store.execute("""DELETE FROM device_action
            WHERE device_id=? AND action=? AND camera_id IS ? AND expires_at>?
            AND EXISTS (SELECT 1 FROM device_access WHERE device_id=device_action.device_id
                AND key_id=? AND revision=? AND role='admin' AND revoked=0)
            AND (camera_id IS NULL OR EXISTS (SELECT 1 FROM device_camera
                WHERE device_id=device_action.device_id AND camera_id=device_action.camera_id))""",
            (session.device, action, cid, int(time.time()), session.key_id, session.grant.revision))
        if count != 1:
            fail(403, "Local approval required for this operation")

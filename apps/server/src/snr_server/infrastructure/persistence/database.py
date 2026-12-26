"""SQLite storage used by the backend and the private local admin CLI."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS shinigami (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
 device_identifier TEXT NOT NULL UNIQUE, device_path TEXT,
 stream_path TEXT NOT NULL UNIQUE, description TEXT,
 width INTEGER NOT NULL CHECK(width > 0),
 height INTEGER NOT NULL CHECK(height > 0),
 fps INTEGER NOT NULL CHECK(fps > 0),
 codec TEXT NOT NULL CHECK(codec = 'h264'),
 bitrate_kbps INTEGER CHECK(bitrate_kbps > 0),
 gop_size INTEGER CHECK(gop_size > 0),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS death_note (
 id INTEGER PRIMARY KEY,
 shinigami_id INTEGER NOT NULL REFERENCES shinigami(id)
   ON DELETE RESTRICT ON UPDATE RESTRICT,
 session_id TEXT NOT NULL UNIQUE,
 ip_address TEXT, device_name TEXT, user_identity TEXT,
 protocol TEXT NOT NULL CHECK(protocol IN ('HLS','LL-HLS','WebRTC')),
 transport TEXT, started_at TEXT NOT NULL, last_seen_at TEXT,
 ended_at TEXT CHECK(ended_at IS NULL OR ended_at >= started_at),
 bytes_sent INTEGER CHECK(bytes_sent >= 0),
 status TEXT NOT NULL CHECK(status IN ('ACTIVE','CLOSED','TIMEOUT','ERROR','UNKNOWN')),
 cause_of_death TEXT, termination_reason TEXT,
 CHECK((status = 'ACTIVE' AND ended_at IS NULL AND cause_of_death IS NULL)
    OR (status != 'ACTIVE' AND ended_at IS NOT NULL AND cause_of_death = 'Heart Attack'))
);
CREATE INDEX IF NOT EXISTS idx_death_note_shinigami_started ON death_note(shinigami_id,started_at);
CREATE INDEX IF NOT EXISTS idx_death_note_started ON death_note(started_at);
CREATE INDEX IF NOT EXISTS idx_death_note_ip_started ON death_note(ip_address,started_at);
CREATE INDEX IF NOT EXISTS idx_death_note_status_seen ON death_note(status,last_seen_at);
"""

SCHEMA_VERSION = 3
ACCESS_SCHEMA = (
    """CREATE TABLE device_access (
        device_id TEXT PRIMARY KEY NOT NULL
            CHECK(length(device_id)=32 AND device_id NOT GLOB '*[^0-9a-f]*'),
        key_id TEXT NOT NULL CHECK(length(key_id)=32 AND key_id NOT GLOB '*[^0-9a-f]*'),
        role TEXT NOT NULL CHECK(role IN ('admin','viewer')),
        revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)),
        revision TEXT NOT NULL CHECK(length(revision)=32 AND revision NOT GLOB '*[^0-9a-f]*'))""",
    """CREATE UNIQUE INDEX one_active_admin ON device_access(role)
        WHERE role='admin' AND revoked=0""",
    """CREATE TABLE device_camera (
        device_id TEXT NOT NULL REFERENCES device_access(device_id) ON DELETE CASCADE,
        camera_id INTEGER NOT NULL REFERENCES shinigami(id) ON DELETE CASCADE,
        PRIMARY KEY(device_id,camera_id))""",
    """CREATE TABLE device_action (
        device_id TEXT PRIMARY KEY NOT NULL REFERENCES device_access(device_id) ON DELETE CASCADE,
        action TEXT NOT NULL CHECK(action IN ('create','update','enable','disable','credentials')),
        camera_id INTEGER REFERENCES shinigami(id) ON DELETE CASCADE,
        expires_at INTEGER NOT NULL,
        CHECK((action='create') = (camera_id IS NULL)))""",
)

def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")

class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 5000")
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise sqlite3.DatabaseError("Database schema newer than this application")
            if version == 0:
                # executescript commits implicitly. Keep DDL and user_version together.
                for statement in SCHEMA.split(";"):
                    if statement.strip():
                        db.execute(statement)
            if version < 2:
                cols = {row[1] for row in db.execute("PRAGMA table_info(death_note)")}
                for name in ("device_id", "encryption_profile"):
                    if name not in cols:
                        db.execute("ALTER TABLE death_note ADD COLUMN " + name + " TEXT")
                cols = {row[1] for row in db.execute("PRAGMA table_info(shinigami)")}
                if "source_type" not in cols:
                    db.execute("""ALTER TABLE shinigami ADD COLUMN source_type TEXT NOT NULL
                        DEFAULT 'device' CHECK(source_type IN ('device','host'))""")
                db.execute("""CREATE TABLE host_publisher (
                    camera_id INTEGER PRIMARY KEY REFERENCES shinigami(id) ON DELETE CASCADE,
                    secret_hash BLOB NOT NULL)""")
            if version < 3:
                for statement in ACCESS_SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version=3")

    def one(self, sql, params=()):
        with self.connect() as db:
            row = db.execute(sql, params).fetchone()
            return dict(row) if row else None

    def all(self, sql, params=()):
        with self.connect() as db:
            return [dict(row) for row in db.execute(sql, params)]

    def execute(self, sql, params=()):
        with self.connect() as db:
            return db.execute(sql, params).rowcount

    def finish_open(self, reason, status="UNKNOWN", camera_id=None):
        sql = """UPDATE death_note SET status=?, ended_at=COALESCE(last_seen_at,started_at),
                 cause_of_death='Heart Attack', termination_reason=? WHERE status='ACTIVE'"""
        params = [status, reason]
        if camera_id is not None:
            sql += " AND shinigami_id=?"
            params.append(camera_id)
        return self.execute(sql, params)

    def expire(self, cutoff):
        return self.execute("""UPDATE death_note SET status='TIMEOUT',
            ended_at=COALESCE(last_seen_at,started_at), cause_of_death='Heart Attack',
            termination_reason='HEARTBEAT_TIMEOUT'
            WHERE status='ACTIVE' AND last_seen_at <= ?""", (cutoff,))

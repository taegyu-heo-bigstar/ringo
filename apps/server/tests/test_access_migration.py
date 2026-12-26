import sqlite3

import pytest

from snr_server.infrastructure.persistence.database import SCHEMA, Store


def old_store(path):
    store = Store(path)
    with store.connect() as db:
        db.executescript(SCHEMA)
        db.executescript("""
            ALTER TABLE death_note ADD COLUMN device_id TEXT;
            ALTER TABLE death_note ADD COLUMN encryption_profile TEXT;
            ALTER TABLE shinigami ADD COLUMN source_type TEXT NOT NULL DEFAULT 'device'
                CHECK(source_type IN ('device','host'));
            CREATE TABLE host_publisher (
                camera_id INTEGER PRIMARY KEY REFERENCES shinigami(id) ON DELETE CASCADE,
                secret_hash BLOB NOT NULL);
            INSERT INTO shinigami (id,name,device_identifier,stream_path,width,height,fps,codec,
                                   created_at,updated_at,source_type)
                VALUES (1,'fixture','host:fixture','live/camera-1',640,360,10,'h264','t','t','host');
            INSERT INTO death_note (id,shinigami_id,session_id,protocol,started_at,status,device_id)
                VALUES (1,1,'fixture','HLS','t','ACTIVE','old-device');
            INSERT INTO host_publisher VALUES (1,x'00');
            PRAGMA user_version=2;
        """)
    return store


def test_existing_v2_migration_preserves_rows_and_keeps_assignments_empty(tmp_path):
    store = old_store(tmp_path / "v2.db")
    tables = ("shinigami", "death_note", "host_publisher")
    before = {table: store.one("SELECT * FROM " + table) for table in tables}
    for _ in range(2):
        store.initialize()
        assert store.one("PRAGMA user_version") == {"user_version": 3}
        assert {table: store.one("SELECT * FROM " + table) for table in tables} == before
        assert store.all("SELECT * FROM device_access") == []
        assert store.all("PRAGMA foreign_key_check") == []
        assert store.one("PRAGMA integrity_check") == {"integrity_check": "ok"}


@pytest.mark.parametrize("existing", [False, True])
def test_migration_failure_rolls_back_and_retries(tmp_path, existing):
    path = tmp_path / "fixture.db"
    store = old_store(path) if existing else Store(path)
    # Force a conflict on the last migration operation in an isolated fixture.
    store.execute("CREATE TABLE device_action (collision INTEGER)")
    original = store.all("SELECT name, sql FROM sqlite_master ORDER BY name")
    with pytest.raises(sqlite3.OperationalError, match="device_action already exists"):
        store.initialize()
    assert store.one("PRAGMA user_version") == {"user_version": 2 if existing else 0}
    assert store.all("SELECT name, sql FROM sqlite_master ORDER BY name") == original
    store.execute("DROP TABLE device_action")
    store.initialize()
    store.initialize()
    assert store.one("PRAGMA user_version") == {"user_version": 3}
    assert store.all("PRAGMA foreign_key_check") == []


def test_newer_database_is_rejected_before_creating_tables(tmp_path):
    store = Store(tmp_path / "newer.db")
    store.execute("PRAGMA user_version=99")
    with pytest.raises(sqlite3.DatabaseError, match="newer"):
        store.initialize()
    assert store.one("PRAGMA user_version") == {"user_version": 99}
    assert store.all("SELECT name FROM sqlite_master") == []

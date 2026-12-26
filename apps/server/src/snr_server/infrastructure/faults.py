"""Bounded local operational fault journal, independent of the SQLite database."""
import json
import logging
import logging.handlers
import threading
import time
from collections import deque
from pathlib import Path
from .persistence.database import utcnow
from ..domain.contracts import CATALOG, CLIENT_CODES

logger = logging.getLogger(__name__)

class JournalHandler(logging.handlers.RotatingFileHandler):
    def __init__(self, manager, *args, **kwargs):
        self.manager = manager
        super().__init__(*args, **kwargs)

    def handleError(self, record):
        self.manager.persistence_ok = False
        # Avoid printing a potentially sensitive record or traceback.
        logger.error("Fault journal write failed")

class FaultManager:
    """Active conditions are observations, not guesses. History survives restart."""
    def __init__(self, log_dir, clock=time.monotonic):
        self.directory = Path(log_dir)
        self.path = self.directory / "faults.jsonl"
        self.clock = clock
        self.lock = threading.RLock()
        self.active = {}
        self.recent = deque(maxlen=500)
        self.last_event = {}
        self.handler = None
        self.persistence_ok = False

    def open(self):
        with self.lock:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                self.recent.clear()
                for path in (Path(str(self.path)+".3"), Path(str(self.path)+".2"),
                             Path(str(self.path)+".1"), self.path):
                    if path.is_file():
                        with path.open(encoding="utf-8", errors="replace") as source:
                            for line in source:
                                try:
                                    event = json.loads(line)
                                    if isinstance(event, dict) and event.get("code") in CATALOG:
                                        self.recent.append(event)
                                except ValueError:
                                    continue
                self.handler = JournalHandler(
                    self, self.path, maxBytes=2*1024*1024, backupCount=3, encoding="utf-8")
                self.handler.setFormatter(logging.Formatter("%(message)s"))
                self.persistence_ok = True
            except OSError:
                logger.exception("Fault journal unavailable; retaining in memory")
                self.persistence_ok = False

    def close(self):
        with self.lock:
            if self.handler:
                self.handler.close()
                self.handler = None

    def _emit(self, code, camera_id, state, source, count=1):
        event = {"at": utcnow(), "code": code, "severity": CATALOG[code],
                 "camera_id": camera_id, "state": state, "source": source, "count": count}
        self.recent.append(event)
        # Do not persist request bodies, URLs, credentials, IPs or arbitrary client text.
        if self.handler:
            try:
                payload = json.dumps(event, ensure_ascii=True, separators=(",", ":"))
                record = logging.LogRecord("faults", logging.INFO, "", 0, payload, (), None)
                # Standard handler reports write failures via handleError.
                self.handler.handle(record)
            except OSError:
                self.persistence_ok = False
                logger.exception("Fault journal write failed")
        return event

    def event(self, code, camera_id=None, source="server", count=1):
        """Rate-limit repeated point events; counts are per emitted batch."""
        if code not in CATALOG:
            raise ValueError("Unknown fault code")
        with self.lock:
            key = (code, camera_id, source)
            now = self.clock()
            if now - self.last_event.get(key, float("-inf")) < 10:
                return
            if len(self.last_event) >= 4096:
                self.last_event = {k:v for k,v in self.last_event.items() if now-v < 10}
                if len(self.last_event) >= 4096:
                    return
            self.last_event[key] = now
            self._emit(code, camera_id, "EVENT", source, count)

    def observe(self, code, present, camera_id=None):
        with self.lock:
            key = (code, camera_id)
            if present and key not in self.active:
                self.active[key] = self._emit(code, camera_id, "OPEN", "supervisor")
            elif not present and key in self.active:
                self.active.pop(key)
                self._emit(code, camera_id, "RESOLVED", "supervisor")

    def snapshot(self, limit=100, grant=None):
        def visible(event):
            cid = event.get("camera_id")
            return grant is None or cid is None or grant.can_view(cid)

        with self.lock:
            return {"active": [row for row in self.active.values() if visible(row)],
                    "recent": [row for row in reversed(self.recent) if visible(row)][:limit],
                    "journal_available": self.persistence_ok,
                    "history_limit": 500}

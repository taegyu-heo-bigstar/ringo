"""Observe real capture progress and recover with a finite retry budget."""
import shutil
import time
import logging

logger = logging.getLogger(__name__)
CAPTURE_CODES = ("CAP_DEVICE_UNAVAILABLE", "ENC_START_FAILED", "ENC_PROCESS_EXITED",
                 "ENC_PROCESS_STALLED", "ENC_PROCESS_MISSING", "STR_NOT_READY")

class Supervisor:
    def __init__(self, store, capture, faults, lock, runtime_path, clock=time.monotonic):
        self.store, self.capture, self.faults, self.lock = store, capture, faults, lock
        self.runtime_path = runtime_path
        self.clock = clock
        self.retries = {}
        self.metrics = {}
        self.media_status = "UNKNOWN"
        self.previous_cpu = None
        self.previous_clock = None

    def reset(self, cid):
        self.retries.pop(cid, None)
        self.faults.observe("DEP_RECOVERY_EXHAUSTED", False, cid)

    def sample_resources(self):
        metrics = {"disk_free_bytes": None, "disk_free_percent": None,
                   "memory_available_bytes": None, "memory_available_percent": None,
                   "cpu_percent": None, "resource_scope": "runtime filesystem and Linux cgroup or OS"}
        try:
            disk = shutil.disk_usage(self.runtime_path)
            metrics["disk_free_bytes"] = disk.free
            metrics["disk_free_percent"] = round(100*disk.free/disk.total, 1)
            self.faults.observe("SYS_DISK_FULL", disk.free == 0)
            self.faults.observe("SYS_DISK_CRITICAL", 0 < disk.free < 64*1024*1024)
            self.faults.observe("SYS_DISK_LOW", disk.free < 512*1024*1024 or disk.free/disk.total < .05)
        except OSError:
            pass
        try:
            with open("/sys/fs/cgroup/memory.max") as f:
                maximum = f.read().strip()
            with open("/sys/fs/cgroup/memory.current") as f:
                used = int(f.read())
            if maximum != "max" and int(maximum) > 0:
                total = int(maximum)
                available = max(0,total-used)
            else:
                raise ValueError
        except (OSError, ValueError):
            try:
                with open("/proc/meminfo") as f:
                    info = {line.split(":")[0]:int(line.split()[1])*1024
                            for line in f if line.startswith(("MemTotal:","MemAvailable:"))}
                total, available = info["MemTotal"], info["MemAvailable"]
            except (OSError, ValueError, KeyError):
                total = available = None
        if total and available is not None:
            metrics["memory_available_bytes"] = available
            metrics["memory_available_percent"] = round(100*available/total,1)
            self.faults.observe("SYS_MEMORY_LOW", available/total < .05)
        # Linux /proc CPU aggregate; explicitly host/VM scope, not per-container.
        try:
            with open("/proc/stat") as f:
                vals = [int(v) for v in f.readline().split()[1:9]]
            total_cpu, idle_cpu = sum(vals), vals[3]+vals[4]
            if self.previous_cpu:
                dt, di = total_cpu-self.previous_cpu[0], idle_cpu-self.previous_cpu[1]
                if dt > 0 and 0 <= di <= dt:
                    metrics["cpu_percent"] = round(100*(dt-di)/dt,1)
                    self.faults.observe("SYS_CPU_HIGH", metrics["cpu_percent"] >= 95)
            self.previous_cpu = (total_cpu,idle_cpu)
        except (OSError, ValueError, IndexError):
            pass
        now = (time.time(),self.clock())
        if self.previous_clock:
            drift = (now[0]-self.previous_clock[0])-(now[1]-self.previous_clock[1])
            if abs(drift) >= 5:
                self.faults.event("SYS_CLOCK_CHANGED")
        self.previous_clock = now
        self.metrics = metrics

    def tick(self):
        self.sample_resources()
        with self.lock:
            rows = self.store.all("SELECT * FROM shinigami")
            paths = self.capture.paths()
            self.media_status = "AVAILABLE" if paths is not None else "UNKNOWN"
            self.faults.observe("STR_CONTROL_UNAVAILABLE", paths is None)
            now = self.clock()
            for row in rows:
                cid = row["id"]
                if not row["enabled"]:
                    self.reset(cid)
                    for code in CAPTURE_CODES:
                        self.faults.observe(code, False, cid)
                    continue
                status, code = self.capture.inspect(row, paths)
                for candidate in CAPTURE_CODES:
                    # Media API uncertainty alone is not proof of recovery.
                    if status not in {"UNKNOWN", "STARTING"}:
                        self.faults.observe(candidate, code == candidate, cid)
                if row.get("source_type") == "host":
                    continue
                state = self.retries.setdefault(cid, {"attempts":0,"next":now,"stable":None})
                if status == "ONLINE":
                    if state["stable"] is None:
                        state["stable"] = now
                    if now-state["stable"] >= 60:
                        self.reset(cid)
                    continue
                state["stable"] = None
                if not code or paths is None:
                    continue
                if state["attempts"] >= 3:
                    self.faults.observe("DEP_RECOVERY_EXHAUSTED", True, cid)
                    continue
                if now < state["next"]:
                    continue
                state["attempts"] += 1
                state["next"] = now + 30 * 2**(state["attempts"]-1)
                logger.info("Capture recovery camera=%s attempt=%s",cid,state["attempts"])
                # Keep actual terminal status distinct from a guessed client end time.
                self.store.finish_open("CAMERA_FAULT_RECOVERY", camera_id=cid)
                self.capture.start(row)

    def snapshot(self):
        with self.lock:
            return {"media_status": self.media_status, "resources": dict(self.metrics),
                    "recovery": {str(k): {"attempts":v["attempts"],
                                          "retry_in_seconds":max(0,round(v["next"]-self.clock()))}
                                 for k,v in self.retries.items()}}

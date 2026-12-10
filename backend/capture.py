"""Host camera discovery and supervised FFmpeg publishers."""
import glob
import os
import platform
import re
import subprocess
import threading
import time
import urllib.request
import json
from pathlib import Path

def list_devices(ffmpeg="ffmpeg", allow_test=False):
    devices = []
    if platform.system() == "Linux":
        seen = set()
        for pattern in ("/dev/v4l/by-id/*", "/dev/v4l/by-path/*", "/dev/video*"):
            for item in sorted(glob.glob(pattern)):
                target = os.path.realpath(item)
                if target in seen or not re.fullmatch(r"/dev/video\d+", target):
                    continue
                seen.add(target)
                devices.append({"identifier": item, "path": target, "label": item, "kind": "v4l2"})
    elif platform.system() == "Windows":
        try:
            result = subprocess.run([ffmpeg, "-hide_banner", "-list_devices", "true",
                                     "-f", "dshow", "-i", "dummy"],
                                    capture_output=True, text=True, errors="replace", timeout=8)
            name = None
            for line in result.stderr.splitlines():
                match = re.search(r'"([^"]+)"\s+\(video\)', line)
                if match:
                    name = match[1]
                    continue
                alt = re.search(r'Alternative name\s+"([^"]+)"', line)
                if alt and name:
                    identifier = alt[1]
                    devices.append({"identifier": identifier, "path": identifier,
                                    "label": name, "kind": "dshow"})
                    name = None
                if "(audio)" in line:
                    name = None
        except (OSError, subprocess.TimeoutExpired):
            pass
    if allow_test:
        devices.append({"identifier": "testsrc2", "path": "testsrc2",
                        "label": "FFmpeg synthetic test pattern", "kind": "lavfi"})
    return devices

def build_command(ffmpeg, camera, device):
    width, height, fps = camera["width"], camera["height"], camera["fps"]
    size = f"{width}x{height}"
    args = [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "warning"]
    if device["kind"] == "lavfi":
        args += ["-re", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}"]
    elif device["kind"] == "v4l2":
        args += ["-f", "v4l2", "-framerate", str(fps), "-video_size", size,
                 "-i", device["path"]]
    elif device["kind"] == "dshow":
        args += ["-f", "dshow", "-framerate", str(fps), "-video_size", size,
                 "-i", "video=" + device["path"]]
    else:
        raise ValueError("Unsupported capture device")
    gop = camera["gop_size"] or fps
    args += ["-an", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
             "-pix_fmt", "yuv420p", "-profile:v", "baseline", "-g", str(gop),
             "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "0"]
    if camera["bitrate_kbps"]:
        rate = str(camera["bitrate_kbps"]) + "k"
        args += ["-b:v", rate, "-maxrate", rate, "-bufsize", rate]
    args += ["-f", "rtsp", "-rtsp_transport", "tcp",
             "rtsp://127.0.0.1:8554/" + camera["stream_path"]]
    return args

class CaptureManager:
    def __init__(self, log_dir, ffmpeg="ffmpeg", allow_test=False):
        self.log_dir = Path(log_dir)
        self.ffmpeg = ffmpeg
        self.allow_test = allow_test
        self.lock = threading.RLock()
        self.processes = {}
        self.started = {}
        self.errors = {}

    def devices(self):
        return list_devices(self.ffmpeg, self.allow_test)

    def start(self, camera):
        cid = camera["id"]
        with self.lock:
            self.stop(cid)
            self.errors.pop(cid, None)
            if not camera["enabled"]:
                return
            device = next((d for d in self.devices()
                           if d["identifier"] == camera["device_identifier"]), None)
            if device is None:
                self.errors[cid] = "Camera device unavailable"
                return
            try:
                self.log_dir.mkdir(parents=True, exist_ok=True)
                with (self.log_dir / f"capture-{cid}.log").open("ab") as out:
                    self.processes[cid] = subprocess.Popen(
                        build_command(self.ffmpeg, camera, device),
                        stdin=subprocess.DEVNULL, stdout=out, stderr=out, shell=False)
                self.started[cid] = time.monotonic()
            except (OSError, ValueError):
                self.errors[cid] = "FFmpeg failed to start"

    def stop(self, cid):
        with self.lock:
            p = self.processes.pop(cid, None)
            self.started.pop(cid, None)
            self.errors.pop(cid, None)
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=3)

    def stop_all(self):
        with self.lock:
            for cid in list(self.processes):
                self.stop(cid)

    def paths(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:9997/v3/paths/list?itemsPerPage=1000",
                                        timeout=2) as response:
                return {p["name"]: p for p in json.load(response)["items"]}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def status(self, camera, paths=None):
        cid = camera["id"]
        with self.lock:
            if not camera["enabled"]:
                return "DISABLED"
            if cid in self.errors:
                return "ERROR"
            p = self.processes.get(cid)
            if p is None:
                return "OFFLINE"
            if p.poll() is not None:
                return "ERROR"
            if paths is None:
                paths = self.paths()
            if paths is None:
                return "UNKNOWN"
            if paths.get(camera["stream_path"], {}).get("ready"):
                return "ONLINE"
            return "STARTING" if time.monotonic() - self.started[cid] < 15 else "ERROR"

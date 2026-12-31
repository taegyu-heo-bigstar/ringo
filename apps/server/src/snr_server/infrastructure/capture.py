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
import uuid
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def list_devices(ffmpeg="ffmpeg", allow_test=False, test_source_count=1):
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
                                    capture_output=True, text=True, errors="replace", timeout=8,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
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
        for number in range(1, test_source_count + 1):
            suffix = "" if number == 1 else f"-{number}"
            label_suffix = "" if number == 1 else f" {number}"
            devices.append({"identifier": "testsrc2" + suffix, "path": "testsrc2",
                            "label": "FFmpeg synthetic test pattern" + label_suffix, "kind": "lavfi"})
    return devices

ENCODERS = ("libx264", "h264_nvenc")
V4L2_INPUT_FORMATS = ("", "mjpeg")
# CBR needs an explicit target; used for NVENC when the camera has no bitrate set.
NVENC_DEFAULT_KBPS = 4000

def build_command(ffmpeg, camera, device, rtsp_url=None, encoder="libx264", v4l2_input_format=""):
    if encoder not in ENCODERS or v4l2_input_format not in V4L2_INPUT_FORMATS:
        raise ValueError("Unsupported encoder configuration")
    width, height, fps = camera["width"], camera["height"], camera["fps"]
    size = f"{width}x{height}"
    args = [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "warning",
            "-progress", "pipe:1", "-stats_period", "2", "-nostats"]
    if device["kind"] == "lavfi":
        args += ["-re", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}"]
    elif device["kind"] == "v4l2":
        args += ["-f", "v4l2"] + (["-input_format", "mjpeg"] if v4l2_input_format == "mjpeg" else []) + ["-framerate", str(fps), "-video_size", size,
                 "-i", device["path"]]
    elif device["kind"] == "dshow":
        args += ["-f", "dshow", "-framerate", str(fps), "-video_size", size,
                 "-i", "video=" + device["path"]]
    else:
        raise ValueError("Unsupported capture device")
    gop = camera["gop_size"] or fps
    if encoder == "h264_nvenc":
        # Explicit opt-in only; no CPU fallback. A missing GPU makes FFmpeg exit
        # and surfaces through the normal capture error states.
        rate = str(camera["bitrate_kbps"] or NVENC_DEFAULT_KBPS) + "k"
        return args + [
            "-an", "-c:v", "h264_nvenc", "-preset", "p1", "-tune", "ull",
            "-pix_fmt", "yuv420p", "-profile:v", "baseline", "-rc", "cbr",
            "-b:v", rate, "-maxrate", rate, "-bufsize", rate,
            "-g", str(gop), "-no-scenecut", "1", "-strict_gop", "1",
            "-bf", "0", "-rc-lookahead", "0", "-delay", "0", "-zerolatency", "1",
            "-f", "rtsp", "-rtsp_transport", "tcp",
            rtsp_url or "rtsp://127.0.0.1:8554/" + camera["stream_path"]]
    args += ["-an", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
             "-pix_fmt", "yuv420p", "-profile:v", "baseline", "-g", str(gop),
             "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "0"]
    if camera["bitrate_kbps"]:
        rate = str(camera["bitrate_kbps"]) + "k"
        args += ["-b:v", rate, "-maxrate", rate, "-bufsize", rate]
    args += ["-f", "rtsp", "-rtsp_transport", "tcp",
             rtsp_url or "rtsp://127.0.0.1:8554/" + camera["stream_path"]]
    return args

class CaptureManager:
    def __init__(self, log_dir, ffmpeg="ffmpeg", allow_test=False, encoder="libx264",
                 v4l2_input_format="", test_source_count=1):
        self.log_dir = Path(log_dir)
        self.ffmpeg = ffmpeg
        self.allow_test = allow_test
        self.encoder = encoder
        self.v4l2_input_format = v4l2_input_format
        self.test_source_count = test_source_count
        self.lock = threading.RLock()
        self.processes = {}
        self.started = {}
        self.errors = {}
        self.progress = {}

    def devices(self):
        return list_devices(self.ffmpeg, self.allow_test, self.test_source_count)

    def start(self, camera):
        cid = camera["id"]
        with self.lock:
            self.stop(cid)
            self.errors.pop(cid, None)
            if not camera["enabled"] or camera.get("source_type") == "host":
                return
            device = next((d for d in self.devices()
                           if d["identifier"] == camera["device_identifier"]), None)
            if device is None:
                self.errors[cid] = "CAP_DEVICE_UNAVAILABLE"
                return
            try:
                self.log_dir.mkdir(parents=True, exist_ok=True)
                with (self.log_dir / f"capture-{cid}.log").open("ab") as out:
                    self.processes[cid] = subprocess.Popen(
                        build_command(self.ffmpeg, camera, device, None, self.encoder, self.v4l2_input_format),
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=out,
                        shell=False, text=True, errors="replace", bufsize=1)
                self.started[cid] = time.monotonic()
                progress = {"frame": 0, "last": self.started[cid]}
                self.progress[cid] = progress
                threading.Thread(target=self.read_progress, args=(self.processes[cid], progress),
                                 daemon=True, name=f"capture-progress-{cid}").start()
            except (OSError, ValueError):
                self.errors[cid] = "ENC_START_FAILED"

    @staticmethod
    def read_progress(process, progress):
        # Drain stdout continuously; never take the manager lock from the reader.
        try:
            with process.stdout as stream:
                for line in stream:
                    if line.startswith("frame="):
                        try:
                            frame = int(line.split("=", 1)[1])
                            if frame > progress["frame"]:
                                progress.update(frame=frame, last=time.monotonic())
                        except ValueError:
                            continue
        except (OSError, ValueError):
            pass

    def stop(self, cid):
        with self.lock:
            p = self.processes.pop(cid, None)
            self.started.pop(cid, None)
            self.progress.pop(cid, None)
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

    def inspect(self, camera, paths):
        cid = camera["id"]
        with self.lock:
            if not camera["enabled"]:
                return "DISABLED", None
            if camera.get("source_type") == "host":
                if paths is None:
                    return "UNKNOWN", None
                path = paths.get(camera["stream_path"], {})
                if path.get("ready") and "H264" in (path.get("tracks") or []):
                    return "ONLINE", None
                return "OFFLINE", "STR_NOT_READY"
            if cid in self.errors:
                return "ERROR", self.errors[cid]
            p = self.processes.get(cid)
            if p is None:
                return "OFFLINE", "ENC_PROCESS_MISSING"
            if p.poll() is not None:
                return "ERROR", "ENC_PROCESS_EXITED"
            now = time.monotonic()
            progress = self.progress.get(cid, {"frame":0,"last":self.started[cid]})
            if now-progress["last"] >= 20:
                return "ERROR", "ENC_PROCESS_STALLED"
            if paths is None:
                return "UNKNOWN", None
            if paths.get(camera["stream_path"], {}).get("ready") and progress["frame"] > 0:
                return "ONLINE", None
            if now-self.started[cid] < 15:
                return "STARTING", None
            return "ERROR", "STR_NOT_READY"

    def status(self, camera, paths=None):
        if paths is None:
            paths = self.paths()
        return self.inspect(camera, paths)[0]

    def disconnect_publisher(self, camera):
        path = (self.paths() or {}).get(camera["stream_path"], {})
        source = path.get("source") or {}
        if source.get("type") != "rtspSession":
            return
        try:
            session_id = uuid.UUID(source["id"])
            request = urllib.request.Request(
                f"http://127.0.0.1:9997/v3/rtsp/sessions/kick/{session_id}", method="POST")
            with urllib.request.urlopen(request, timeout=2):
                pass
        except (OSError, ValueError, KeyError):
            logger.warning("Could not disconnect RTSP publisher for camera %s", camera["id"])

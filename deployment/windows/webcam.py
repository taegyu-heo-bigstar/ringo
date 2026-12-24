"""Publish one explicitly selected DirectShow webcam to local Ringo."""
import argparse
import json
import logging
import re
import socket
import subprocess
import sys
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps/server/src"))
from snr_server.infrastructure.capture import CaptureManager, build_command, list_devices


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    match = re.fullmatch(r"live/(camera-[1-9][0-9]*)", config["path"])
    if (not match or config["username"] != match[1]
            or not re.fullmatch(r"[A-Za-z0-9_-]{43}", config["password"])
            or not 1 <= config["port"] <= 65535):
        raise ValueError("Invalid publisher config")
    config["stream_path"] = config["path"]
    return config


def publish(ffmpeg, config, device):
    url = f'rtsp://{config["username"]}:{config["password"]}@127.0.0.1:{config["port"]}/{config["path"]}'
    command = build_command(ffmpeg, config, device, url)
    # Normalize DirectShow timestamp jitter before producing fixed-rate H.264.
    index = command.index("-an")
    command[index:index] = ["-vf", f'fps={config["fps"]}']
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, errors="replace",
                          creationflags=subprocess.CREATE_NO_WINDOW) as process:
        started = time.monotonic()
        progress = {"frame": 0, "last": started}
        last_error = []

        def read_errors():
            for line in process.stderr:
                last_error[:] = [line.strip().replace(config["password"], "[redacted]")]

        readers = [
            threading.Thread(target=CaptureManager.read_progress, args=(process, progress), daemon=True),
            threading.Thread(target=read_errors, daemon=True),
        ]
        for reader in readers:
            reader.start()
        streaming = False
        try:
            while process.poll() is None:
                if not streaming and progress["frame"]:
                    streaming = True
                    logging.info("Streaming %s at %sx%s/%s fps", config["path"],
                                 config["width"], config["height"], config["fps"])
                timeout = 10 if streaming else 20
                if time.monotonic() - progress["last"] > timeout:
                    logging.warning("No new camera frames for %s seconds", timeout)
                    break
                time.sleep(1)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            for reader in readers:
                reader.join()
        logging.info("Publisher disconnected (exit=%s) %s", process.returncode,
                     last_error[-1] if last_error else "")


def supervise(args):
    previous = None
    while True:
        try:
            config = load_config(args.config)
            device = next((item for item in list_devices(args.ffmpeg)
                           if item["identifier"] == args.device), None)
            if device is None:
                state = "Waiting for the selected DirectShow camera"
            else:
                with socket.create_connection(("127.0.0.1", config["port"]), timeout=2):
                    pass
                logging.info("Starting publisher for %s", config["path"])
                publish(args.ffmpeg, config, device)
                state = None
        except (ValueError, KeyError, TypeError):
            state = "Waiting for a valid publisher JSON config"
        except FileNotFoundError:
            state = "Publisher config or FFmpeg executable is missing"
        except OSError:
            state = "Waiting for the local Docker RTSP listener or FFmpeg"
        if state and state != previous:
            logging.warning("%s", state)
        previous = state
        time.sleep(3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--list", action="store_true", help="List DirectShow video names and stable IDs")
    parser.add_argument("--config", type=Path, help="Publisher JSON from Ringo")
    parser.add_argument("--device", help="Exact DirectShow device ID from --list")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This publisher requires Windows and DirectShow")
    if args.list:
        for device in list_devices(args.ffmpeg):
            print(f'{device["label"]}\n  {device["identifier"]}')
        return
    if not args.config or not args.device:
        parser.error("--config and --device are required")
    handler = RotatingFileHandler(args.config.with_suffix(".log"), maxBytes=1024 * 1024,
                                  backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        supervise(args)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

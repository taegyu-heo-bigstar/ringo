"""Wait for the media server before starting the single backend process."""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# The script is executed by path; include the application root explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.settings import Settings

def request(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=2) as response:
        return json.load(response)

def health():
    # Verify the complete local gateway/API route, including the identity check.
    settings = Settings.from_env()
    headers = {} if settings.local_dev else {"Tailscale-User-Login": settings.owner_login}
    try:
        data = request("http://127.0.0.1:8080/api/v1/health", headers)
        media = request("http://127.0.0.1:9997/v3/paths/list")
        return data.get("status") == "ok" and isinstance(media, dict) and "items" in media
    except (OSError, ValueError, TypeError):
        return False

def main():
    if sys.argv[1:] == ["--health"]:
        raise SystemExit(0 if health() else 1)
    Settings.from_env().validate()
    deadline = time.monotonic() + 45
    while True:
        try:
            data = request("http://127.0.0.1:9997/v3/paths/list")
            if isinstance(data, dict) and "items" in data:
                break
        except (OSError, ValueError, TypeError):
            pass
        if time.monotonic() >= deadline:
            raise SystemExit("MediaMTX control API did not become ready")
        time.sleep(1)
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "backend.main:app",
                              "--host", "127.0.0.1", "--port", "8000", "--workers", "1",
                              "--no-proxy-headers"])

if __name__ == "__main__":
    main()

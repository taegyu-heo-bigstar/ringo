from datetime import datetime

DEFAULT_NAMES = ("ryuk", "rem", "shinigami-dai-o", "sidoh", "gelus", "midora")
CAMERA_FIELDS = ("name", "device_identifier", "description", "width", "height", "fps",
                 "codec", "bitrate_kbps", "gop_size", "enabled")
STREAM_FIELDS = ("device_identifier", "width", "height", "fps", "codec",
                 "bitrate_kbps", "gop_size", "enabled")
def choose_name(names):
    names = set(names)
    for name in DEFAULT_NAMES:
        if name not in names:
            return name
    n = 1
    while f"shinigami-{n:02d}" in names:
        n += 1
    return f"shinigami-{n:02d}"

def present_session(row):
    row = dict(row)
    end = row["ended_at"] or row["last_seen_at"] or row["started_at"]
    row["duration_seconds"] = max(0, (datetime.fromisoformat(end) -
                                        datetime.fromisoformat(row["started_at"])).total_seconds())
    row["end_time_estimated"] = row["status"] in {"TIMEOUT", "UNKNOWN"}
    return row


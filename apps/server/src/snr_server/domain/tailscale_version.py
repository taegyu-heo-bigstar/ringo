"""Advisory only. Version does not attest a negotiated PQC handshake."""
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from .contracts import load_contract

POLICY = load_contract("tailscale-policy.json")
RECOMMENDED = POLICY["recommended_min"]
# Accept short version and Tailscale's long build hash suffix, not arbitrary strings.
PATTERN = re.compile(r"v?([0-9]{1,5})\.([0-9]{1,5})(?:\.([0-9]{1,5}))?(?:-t[0-9a-f]+(?:-g[0-9a-f]+)?|\+[A-Za-z0-9.-]+)?", re.ASCII)

def parse_version(raw):
    if not isinstance(raw, str) or len(raw)>128:
        return None
    match=PATTERN.fullmatch(raw.strip())
    if not match:
        return None
    return tuple(int(x or 0) for x in match.groups())

def assess(raw):
    version=parse_version(raw)
    state=("UNKNOWN" if version is None else
           "BELOW_RECOMMENDED" if version<parse_version(RECOMMENDED) else
           "MEETS_RECOMMENDATION")
    return {"version":".".join(map(str,version)) if version is not None else None,
            "recommended_min":RECOMMENDED, "minimum_supported":None,
            "status":state,"pqc_handshake":"UNKNOWN","enforcement":"advisory_only"}

def probe_daemon():
    """Read only the daemon version; never return, log or retain the peer list."""
    try:
        result=subprocess.run(["tailscale","status","--json"],capture_output=True,
                              text=True,timeout=3,check=True)
        data=json.loads(result.stdout)
        version=assess(data.get("Version"))
        return version["version"]
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, AttributeError):
        return None

def host_advisory():
    supplied=os.getenv("SNR_TAILSCALE_HOST_VERSION")
    if supplied:
        data=assess(supplied)
        # Reported by local operator or launcher, not a live daemon attestation.
        source="HOST_REPORTED" if data["version"] else "UNKNOWN"
    else:
        data=assess(probe_daemon())
        source="LOCAL_DAEMON_AT_STARTUP" if data["version"] else "UNKNOWN"
    return {**data,"source":source,
            "evaluated_at":datetime.now(timezone.utc).isoformat(),
            "freshness":"STARTUP_SNAPSHOT"}

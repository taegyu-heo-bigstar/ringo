"""Optional local diagnostic/Compose launcher. No API credentials or daemon socket mount."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"apps/server/src"))
from snr_server.domain.tailscale_version import assess, probe_daemon

def main():
    parser=argparse.ArgumentParser(description="Check local Tailscale daemon version; advisory only.")
    parser.add_argument("--compose",nargs=argparse.REMAINDER,help="Run Docker Compose with a host-version snapshot")
    args=parser.parse_args()
    data=assess(probe_daemon())
    print("Tailscale Host:",data["version"] or "UNKNOWN","/ recommended >=",data["recommended_min"],flush=True)
    if data["status"]=="BELOW_RECOMMENDED":
        print("WARNING: Tailscale below recommended version; normal operation is not blocked.",flush=True)
    elif data["status"]=="UNKNOWN":
        print("INFO: Unable to determine daemon version; normal operation is not blocked.",flush=True)
    if args.compose is not None:
        if not args.compose:
            parser.error("--compose requires Docker Compose arguments")
        env=os.environ.copy()
        env["SNR_TAILSCALE_HOST_VERSION"]=data["version"] or ""
        return subprocess.run(["docker","compose",*args.compose],cwd=ROOT,env=env).returncode
    return 0

if __name__=="__main__":
    raise SystemExit(main())

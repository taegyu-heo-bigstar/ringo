#!/usr/bin/env python3
"""Generate an opt-in, read-only RTSP account without modifying the baseline config."""
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]/"infrastructure/mediamtx/mediamtx.yml"
USER=re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def generate(base,user,password):
    if not USER.fullmatch(user) or user=="any" or len(password)<32:
        raise ValueError("unique username and >=32-character password required")
    listener="rtspAddress: 127.0.0.1:8554"
    anchor="paths:\n"
    if base.count(listener)!=1 or base.count(anchor)!=1 or base.count("authMethod: internal")!=1:
        raise ValueError("unexpected baseline; review manually")
    # MediaMTX supports SHA-256 credentials. No plaintext secret in generated YAML.
    phash="sha256:"+base64.b64encode(hashlib.sha256(password.encode()).digest()).decode()
    entry="  - user: "+json.dumps(user)+"\n    pass: "+json.dumps(phash)+"\n    permissions:\n      - action: read\n        path: live/camera-1\n"
    return base.replace(listener,"rtspAddress: 0.0.0.0:8554").replace(anchor,entry+anchor)

def main():
    if len(sys.argv)!=2:
        raise SystemExit("Usage: RINGO_RTSP_USER=... RINGO_RTSP_PASSWORD=... python scripts/make-watari-mediamtx-config.py /absolute/output.yml")
    path=Path(sys.argv[1]).resolve()
    text=generate(BASE.read_text(),os.environ["RINGO_RTSP_USER"],os.environ["RINGO_RTSP_PASSWORD"])
    # Do not overwrite an existing file or create symlink targets.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
    with os.fdopen(fd,"w") as f:
        f.write(text)
    print("Managed configuration created. Keep it outside the repository.")

if __name__=="__main__":
    main()

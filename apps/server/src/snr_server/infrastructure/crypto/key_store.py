"""POSIX-only, owner-private key files; local OS/volume trust is required.
Not encrypted at rest. No keys in SQLite, env vars, logs, or HTTP responses.
"""
import contextlib
import json
import os
import secrets
import stat
import time
from pathlib import Path
from .primitives import HEX_ID, b64, unb64, new_id

class KeyStore:
    def __init__(self, path):
        self.path = Path(path)

    def prepare(self):
        if os.name != "posix":
            raise OSError("Experimental key store requires POSIX")
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info=self.path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise OSError("Key directory must be owned by the service user and mode 0700")

    @contextlib.contextmanager
    def locked(self):
        import fcntl
        self.prepare()
        fd=os.open(self.path/".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
                raise OSError("Unsafe key lock")
            fcntl.flock(fd,fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def _file(self, device):
        if not isinstance(device,str) or not HEX_ID.fullmatch(device):
            raise ValueError("Invalid device ID")
        return self.path/(device+".json")

    def _read(self, device):
        try:
            fd=os.open(self._file(device),os.O_RDONLY|os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            info=os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
                raise OSError("Unsafe key file")
            data=json.load(source)
        if not isinstance(data,dict) or data.get("device")!=device or data.get("state") not in ("PENDING","VERIFIED","ACTIVE","REVOKED"):
            raise OSError("Invalid key metadata")
        if data["state"]!="REVOKED":
            unb64(data["master"],32)
        return data

    def _write(self, device, data):
        target=self._file(device)
        tmp=self.path/(".tmp-"+new_id())
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as out:
                json.dump(data,out,separators=(",",":"))
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp,target)
            dirfd=os.open(self.path,os.O_RDONLY|os.O_DIRECTORY)
            try: os.fsync(dirfd)
            finally: os.close(dirfd)
        finally:
            tmp.unlink(missing_ok=True)

    def _purge(self):
        now=time.time()
        for path in self.path.glob("*.json"):
            if not HEX_ID.fullmatch(path.stem):
                continue
            row=self._read(path.stem)
            if row and row["state"] in ("PENDING","VERIFIED") and row["expires"]<=now:
                self._write(path.stem,{"device":path.stem,"state":"REVOKED","key_id":row["key_id"]})

    def issue(self, origin, ttl=60):
        with self.locked():
            self._purge()
            if sum(1 for f in self.path.glob("*.json") if (r:=self._read(f.stem)) and r["state"]!="REVOKED")>=32:
                raise ValueError("Device capacity reached")
            device=new_id()
            row={"device":device,"key_id":new_id(),"master":b64(secrets.token_bytes(32)),
                 "state":"PENDING","expires":time.time()+ttl,"origin":origin}
            self._write(device,row)
            return {"profile":"SNR-HLS-GCM-1","device":device,"key_id":row["key_id"],
                    "master":row["master"],"origin":origin,"expires":int(row["expires"])}

    def get(self, device):
        with self.locked():
            row=self._read(device)
            if row and row["state"] in ("PENDING","VERIFIED") and row["expires"]<=time.time():
                row={"device":device,"state":"REVOKED","key_id":row["key_id"]}
                self._write(device,row)
            return row

    def verify_enrollment(self, device, expected_key_id):
        with self.locked():
            self._purge()
            row=self._read(device)
            if not row or row["state"]!="PENDING" or row["key_id"]!=expected_key_id:
                return False
            row["state"]="VERIFIED"
            self._write(device,row)
            return True

    def approve(self, device):
        with self.locked():
            self._purge()
            row=self._read(device)
            if not row or row["state"]!="VERIFIED":
                raise ValueError("No verified pending enrollment")
            row["state"]="ACTIVE"
            row.pop("expires",None)
            self._write(device,row)

    def revoke(self, device):
        with self.locked():
            row=self._read(device)
            if not row:
                raise ValueError("Unknown device")
            if row["state"] != "REVOKED":
                self._write(device,{"device":device,"key_id":row["key_id"],"state":"REVOKED"})

    def list(self):
        with self.locked():
            self._purge()
            return [{k:r[k] for k in ("device","key_id","state")} for p in sorted(self.path.glob("*.json"))
                    if HEX_ID.fullmatch(p.stem) and (r:=self._read(p.stem))]

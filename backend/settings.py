import os
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Settings:
    db_path: Path = Path("runtime/data/shinigami.db")
    log_dir: Path = Path("runtime/logs")
    ffmpeg: str = "ffmpeg"
    local_dev: bool = False
    owner_login: str = ""
    public_origin: str = ""
    trust_forwarded_ip: bool = False
    allow_test_source: bool = False
    hls_protocol: str = "LL-HLS"
    webrtc: bool = False
    heartbeat_seconds: int = 15
    timeout_seconds: int = 45

    @classmethod
    def from_env(cls):
        flag = lambda name: os.getenv(name, "0") == "1"
        return cls(
            db_path=Path(os.getenv("SNR_DB_PATH", "runtime/data/shinigami.db")),
            log_dir=Path(os.getenv("SNR_LOG_DIR", "runtime/logs")),
            ffmpeg=os.getenv("SNR_FFMPEG", "ffmpeg"),
            local_dev=flag("SNR_LOCAL_DEV"),
            owner_login=os.getenv("SNR_OWNER_LOGIN", ""),
            public_origin=os.getenv("SNR_PUBLIC_ORIGIN", "").rstrip("/"),
            trust_forwarded_ip=flag("SNR_TRUST_FORWARDED_IP"),
            allow_test_source=flag("SNR_ENABLE_TEST_SOURCE"),
            hls_protocol=os.getenv("SNR_HLS_PROTOCOL", "LL-HLS"),
            webrtc=flag("SNR_WEBRTC"),
        )

    def validate(self):
        from urllib.parse import urlsplit
        if self.hls_protocol not in {"HLS", "LL-HLS"}:
            raise ValueError("SNR_HLS_PROTOCOL must be HLS or LL-HLS")
        if not self.local_dev:
            url = urlsplit(self.public_origin)
            if not self.owner_login or url.scheme != "https" or not url.hostname or url.path or url.query or url.fragment or url.username:
                raise ValueError("Set SNR_OWNER_LOGIN and HTTPS SNR_PUBLIC_ORIGIN; or explicitly enable local-only development")
        if not 0 < self.heartbeat_seconds < self.timeout_seconds:
            raise ValueError("Invalid session timeouts")

import os
from dataclasses import dataclass, field
import re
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
    crypto_mode: str = "OFF"
    crypto_experimental: bool = False
    hls_cdn_secret: str = field(default="", repr=False)
    key_store_path: Path = Path("runtime/keys")
    heartbeat_seconds: int = 15
    timeout_seconds: int = 45
    host_rtsp_port: int = 0
    video_encoder: str = "libx264"
    v4l2_input_format: str = ""
    test_source_count: int = 1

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
            crypto_mode=os.getenv("SNR_CRYPTO_MODE","OFF"),
            crypto_experimental=flag("SNR_CRYPTO_EXPERIMENTAL"),
            hls_cdn_secret=os.getenv("SNR_HLS_CDN_SECRET",""),
            key_store_path=Path(os.getenv("SNR_KEY_STORE_PATH","runtime/keys")),
            host_rtsp_port=int(os.getenv("SNR_HOST_RTSP_PORT", "0")),
            video_encoder=os.getenv("SNR_VIDEO_ENCODER", "") or "libx264",
            v4l2_input_format=os.getenv("SNR_V4L2_INPUT_FORMAT", ""),
            test_source_count=int(os.getenv("SNR_TEST_SOURCE_COUNT", "1")),
        )

    def validate(self):
        from urllib.parse import urlsplit
        if self.crypto_mode not in {"OFF","REQUIRED"}:
            raise ValueError("Invalid crypto mode")
        if not self.local_dev and self.crypto_mode == "OFF":
            raise ValueError("Remote mode requires device authentication (SNR_CRYPTO_MODE=REQUIRED)")
        if self.crypto_mode=="REQUIRED" and (not self.crypto_experimental or self.hls_protocol!="HLS" or self.webrtc):
            raise ValueError("REQUIRED needs explicit experimental opt-in, HLS and WebRTC disabled")
        if self.crypto_mode=="REQUIRED" and not re.fullmatch(r"[0-9a-f]{64}",self.hls_cdn_secret):
            raise ValueError("REQUIRED needs a locally generated 32-byte HLS CDN credential (hex)")
        if self.hls_protocol not in {"HLS", "LL-HLS"}:
            raise ValueError("SNR_HLS_PROTOCOL must be HLS or LL-HLS")
        if not self.local_dev:
            url = urlsplit(self.public_origin)
            if not self.owner_login or url.scheme != "https" or not url.hostname or url.path or url.query or url.fragment or url.username:
                raise ValueError("Set SNR_OWNER_LOGIN and HTTPS SNR_PUBLIC_ORIGIN; or explicitly enable local-only development")
        if not 0 < self.heartbeat_seconds < self.timeout_seconds:
            raise ValueError("Invalid session timeouts")
        if not 0 <= self.host_rtsp_port <= 65535:
            raise ValueError("Invalid Windows camera RTSP port")
        if self.video_encoder not in {"libx264", "h264_nvenc"}:
            raise ValueError("SNR_VIDEO_ENCODER must be libx264 or h264_nvenc")
        if self.v4l2_input_format not in {"", "mjpeg"}:
            raise ValueError("SNR_V4L2_INPUT_FORMAT must be empty or mjpeg")
        if not 1 <= self.test_source_count <= 4:
            raise ValueError("SNR_TEST_SOURCE_COUNT must be between 1 and 4")

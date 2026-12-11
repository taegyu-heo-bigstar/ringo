from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Protocol = Literal["HLS", "LL-HLS", "WebRTC"]
Status = Literal["ACTIVE", "CLOSED", "TIMEOUT", "ERROR", "UNKNOWN"]

class CameraInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,31}$")
    device_identifier: str = Field(min_length=1, max_length=1024)
    description: str | None = Field(default=None, max_length=1000)
    width: int = Field(default=1280, ge=2, le=7680)
    height: int = Field(default=720, ge=2, le=4320)
    fps: int = Field(default=30, ge=1, le=120)
    codec: Literal["h264"] = "h264"
    bitrate_kbps: int | None = Field(default=2000, gt=0, le=100000)
    gop_size: int | None = Field(default=None, gt=0, le=1200)
    enabled: bool = True

    @field_validator("width", "height")
    @classmethod
    def even_dimensions(cls, value):
        if value % 2:
            raise ValueError("H.264 yuv420p requires even dimensions")
        return value

class SessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shinigami_id: int = Field(gt=0)
    protocol: Protocol

class CloseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["USER_STOP", "CAMERA_SWITCH", "PROTOCOL_SWITCH",
                    "PAGE_EXIT", "PLAYBACK_ERROR"] = "USER_STOP"

class ClientFaultInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=64)
    camera_id: int | None = Field(default=None, gt=0)


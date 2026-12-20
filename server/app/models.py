from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

AlertKind = Literal["sos", "fall", "inactivity", "low_battery"]
AlertStatus = Literal["open", "acknowledged", "resolved"]
Confidence = Literal["low", "medium", "high"]
Zone = Literal["unknown", "empty", "low", "mid", "tall"]


def now() -> datetime:
    return datetime.now(timezone.utc)


class AlertIn(BaseModel):
    device_id: str
    kind: AlertKind
    triggered_at: Optional[datetime] = None
    battery_pct: Optional[int] = Field(None, ge=0, le=100)
    peak_g: Optional[float] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    # What raised it: "imu" (pendant), "button", "room_sensor" (HC-SR04 floor zone) or "simulated".
    source: Optional[str] = None
    # How sure the device is; a pendant fall the room sensor also saw is "high".
    confidence: Optional[Confidence] = None
    # Floor-zone state at the time, when the device has a room sensor.
    zone: Optional[Zone] = None


class Alert(AlertIn):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    status: AlertStatus = "open"
    created_at: datetime = Field(default_factory=now)
    acknowledged_by: Optional[str] = None
    resolved_note: Optional[str] = None
    # Fall replay summary (app/motion.py); the frames are at GET /alerts/{id}/motion.
    motion: Optional[dict] = None


class Heartbeat(BaseModel):
    device_id: str
    battery_pct: Optional[int] = None
    wifi_rssi: Optional[int] = None
    uptime_s: Optional[int] = None
    zone: Optional[Zone] = None
    # Smart shoe: gait trend (slower strides = rising fall risk) and how often obstacles were flagged.
    steps: Optional[int] = None
    stride_s: Optional[float] = None
    obstacle_alerts: Optional[int] = None
    # Buzzer volume 0-100 the device is using now.
    volume: Optional[int] = Field(None, ge=0, le=100)


class Device(BaseModel):
    device_id: str
    last_seen: datetime
    battery_pct: Optional[int] = None
    zone: Optional[Zone] = None
    steps: Optional[int] = None
    stride_s: Optional[float] = None
    obstacle_alerts: Optional[int] = None
    volume: Optional[int] = None
    online: bool = True
    # Pending settings for the device (volume / test sound), same as in the stream reply.
    cfg: Optional[dict] = None


class VolumeIn(BaseModel):
    volume: int = Field(ge=0, le=100)


class AckIn(BaseModel):
    caregiver: str = "caregiver"


class ResolveIn(BaseModel):
    note: Optional[str] = None


class PushRegistration(BaseModel):
    token: str
    caregiver: str = "caregiver"

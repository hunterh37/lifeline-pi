from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

AlertKind = Literal["sos", "fall", "inactivity", "low_battery"]
AlertStatus = Literal["open", "acknowledged", "resolved"]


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


class Alert(AlertIn):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    status: AlertStatus = "open"
    created_at: datetime = Field(default_factory=now)
    acknowledged_by: Optional[str] = None
    resolved_note: Optional[str] = None


class Heartbeat(BaseModel):
    device_id: str
    battery_pct: Optional[int] = None
    wifi_rssi: Optional[int] = None
    uptime_s: Optional[int] = None


class Device(BaseModel):
    device_id: str
    last_seen: datetime
    battery_pct: Optional[int] = None
    online: bool = True


class AckIn(BaseModel):
    caregiver: str = "caregiver"


class ResolveIn(BaseModel):
    note: Optional[str] = None


class PushRegistration(BaseModel):
    token: str
    caregiver: str = "caregiver"

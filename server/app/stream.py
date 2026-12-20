"""Raw IMU research stream: devices POST sample batches, Studio pages subscribe live.

Device -> relay (HTTP, any network; the ESP32 batches every ~200 ms, the USB bridge does the same):

    POST /stream/{device_id}/frames
    {
      "imu": "LSM6DS3",              # or "MPU-6050"
      "accel_range_g": 16,           # full-scale range the sensor is configured for (clipping QC)
      "gyro_range_dps": 2000,
      "dropped": 0,                  # samples the device threw away so far (ring buffer overflow)
      "sonar": false,                # true: also feed the rows to the EchoStep sonar mapper
      "boot": 3141592653,            # random per boot, so a reboot is not mistaken for duplicates
      "timing": "fifo",              # "polled" (t_us = I2C read time, jitter is real) or "fifo"
                                     # (BMI160: sensor-clocked samples, t_us reconstructed, so dt
                                     #  jitter describes the reconstruction, not acquisition)
      "samples": [[idx, t_us, ax, ay, az, gx, gy, gz, r1_cm, r2_cm], ...]
    }

    idx   u32 sample counter assigned at acquisition, so a gap in idx = a lost sample wherever it was lost
    t_us  device monotonic clock (esp_timer) at the I2C read, microseconds
    ax..  g;  gx.. deg/s;  r1/r2 sonar range in cm (-1 none, 0 no echo), optional

Studio -> relay:  WS /stream/live/{device_id}  (JSON "samples", "stats" and "status" events)
                  GET /stream/devices          (per-device counters + rolling data-quality figures)

If LIFELINE_STREAM_TOKEN is set, every call needs it: ?token=... or header "X-Stream-Token".
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional

from fastapi import APIRouter, Header, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from . import device_settings, motion

QC_WINDOW_S = 5.0
NOMINAL_DT_MS = 10.0          # 100 Hz
LATE_FACTOR = 1.5             # a gap > 1.5x nominal counts as a late sample
CLIP_FRACTION = 0.995         # |value| >= 99.5 % of full scale counts as clipped

router = APIRouter(prefix="/stream", tags=["stream"])

# Set by app.main so shoe-mode batches also reach the sonar mapper: (device_id, rows) -> warn | None
sonar_sink: Optional[Callable[[str, list], Awaitable[Optional[dict]]]] = None


class Frames(BaseModel):
    imu: str = "unknown"
    accel_range_g: float = Field(16, gt=0)
    gyro_range_dps: float = Field(2000, gt=0)
    dropped: int = Field(0, ge=0)
    sonar: bool = False
    boot: int = 0                  # random per device boot: a new value means idx/t_us restarted
    timing: str = "polled"         # "polled": t_us = read time; "fifo": t_us reconstructed from sensor ODR
    meta: dict = Field(default_factory=dict)
    samples: list[list[float]] = Field(default_factory=list, max_length=2000)


@dataclass
class DeviceStream:
    device_id: str
    imu: str = "unknown"
    timing: str = "polled"
    accel_range_g: float = 16
    gyro_range_dps: float = 2000
    meta: dict = field(default_factory=dict)
    batches: int = 0
    samples: int = 0
    lost_samples: int = 0          # gaps in idx (device overflow + transport loss)
    duplicate_samples: int = 0     # idx already seen (retried batch)
    device_dropped: int = 0
    clipped_samples: int = 0
    reboots: int = 0               # boot id changed
    malformed_rows: int = 0
    boot: Optional[int] = None
    last_idx: Optional[int] = None
    last_t_us: Optional[int] = None
    first_recv: Optional[float] = None
    last_recv: Optional[float] = None
    _recent: deque = field(default_factory=deque)   # (recv, n, [dt_ms], clipped, lost)
    subscribers: set = field(default_factory=set)

    def ingest(self, body: Frames, recv: float) -> list[list[float]]:
        """Update counters and QC; returns the rows that are new (duplicates removed)."""
        self.imu, self.accel_range_g, self.gyro_range_dps = body.imu, body.accel_range_g, body.gyro_range_dps
        self.device_dropped = body.dropped
        self.timing = body.timing
        if body.meta:
            self.meta = body.meta
        if self.boot is not None and body.boot != self.boot:
            self.reboots += 1
            self.last_idx = self.last_t_us = None
        self.boot = body.boot
        a_lim, g_lim = body.accel_range_g * CLIP_FRACTION, body.gyro_range_dps * CLIP_FRACTION
        fresh, dts, clipped, lost = [], [], 0, 0
        for row in body.samples:
            if len(row) < 8 or not all(math.isfinite(v) for v in row[:8]):
                self.malformed_rows += 1
                continue
            idx, t_us = int(row[0]), int(row[1])
            if self.last_idx is not None:
                if idx <= self.last_idx:          # resent batch (device retried after a timeout)
                    self.duplicate_samples += 1
                    continue
                steps = idx - self.last_idx
                lost += steps - 1
                if self.last_t_us is not None and t_us > self.last_t_us:
                    dts.append((t_us - self.last_t_us) / 1000.0 / steps)
            self.last_idx, self.last_t_us = idx, t_us
            if any(abs(v) >= a_lim for v in row[2:5]) or any(abs(v) >= g_lim for v in row[5:8]):
                clipped += 1
            fresh.append(row)
        self.batches += 1
        self.samples += len(fresh)
        self.lost_samples += lost
        self.clipped_samples += clipped
        self.first_recv = self.first_recv or recv
        self.last_recv = recv
        self._recent.append((recv, len(fresh), dts, clipped, lost))
        while self._recent and recv - self._recent[0][0] > QC_WINDOW_S:
            self._recent.popleft()
        return fresh

    def qc(self, now: Optional[float] = None) -> dict:
        """Rolling data-quality figures over the last QC_WINDOW_S seconds of arrivals.

        dt figures are on the device clock (per-sample spacing, gaps divided by the samples lost
        in them, so a lost sample shows up in lost_pct and not as a 20 ms dt)."""
        now = now or time.time()
        recent = [r for r in self._recent if now - r[0] <= QC_WINDOW_S]
        dts = [d for r in recent for d in r[2]]
        n = sum(r[1] for r in recent)
        lost = sum(r[4] for r in recent)
        clipped = sum(r[3] for r in recent)
        span = sum(dts)
        out = {
            "window_s": QC_WINDOW_S,
            "samples": n,
            "rate_hz": round(1000.0 * len(dts) / span, 2) if span > 0 else None,
            "dt_ms_mean": round(span / len(dts), 3) if dts else None,
            "dt_ms_std": None,
            "dt_ms_max": round(max(dts), 3) if dts else None,
            "late_pct": None,
            "lost_pct": round(100.0 * lost / (n + lost), 2) if n + lost else None,
            "clipped_pct": round(100.0 * clipped / n, 2) if n else None,
            "arrival_hz": round(n / QC_WINDOW_S, 1),
        }
        if len(dts) > 1:
            m = span / len(dts)
            out["dt_ms_std"] = round(math.sqrt(sum((d - m) ** 2 for d in dts) / (len(dts) - 1)), 3)
            out["late_pct"] = round(100.0 * sum(d > NOMINAL_DT_MS * LATE_FACTOR for d in dts) / len(dts), 2)
        return out

    def summary(self) -> dict:
        now = time.time()
        return {
            "device_id": self.device_id, "imu": self.imu, "timing": self.timing, "accel_range_g": self.accel_range_g,
            "gyro_range_dps": self.gyro_range_dps, "meta": self.meta,
            "live": self.last_recv is not None and now - self.last_recv < 3.0,
            "batches": self.batches, "samples": self.samples, "lost_samples": self.lost_samples,
            "duplicate_samples": self.duplicate_samples, "device_dropped_samples": self.device_dropped,
            "clipped_samples": self.clipped_samples, "reboots": self.reboots,
            "malformed_rows": self.malformed_rows, "first_recv": self.first_recv,
            "last_recv": self.last_recv, "subscribers": len(self.subscribers), "qc": self.qc(now),
        }


streams: dict[str, DeviceStream] = {}


def _check_token(token: Optional[str]) -> bool:
    want = os.environ.get("LIFELINE_STREAM_TOKEN")
    return not want or token == want


def _require(token: Optional[str], header: Optional[str]):
    if not _check_token(token or header):
        raise HTTPException(401, "bad or missing stream token")


def _stream(device_id: str) -> DeviceStream:
    if device_id not in streams:
        streams[device_id] = DeviceStream(device_id)
    return streams[device_id]


def samples_event(device_id: str, rows: list[list[float]], recv: float) -> str:
    cols = list(zip(*[r[:8] for r in rows]))
    return json.dumps({
        "event": "samples", "device_id": device_id, "recv": recv,
        "idx": [int(v) for v in cols[0]], "t_us": [int(v) for v in cols[1]],
        "ax": cols[2], "ay": cols[3], "az": cols[4], "gx": cols[5], "gy": cols[6], "gz": cols[7],
    })


async def _fanout(s: DeviceStream, text: str) -> None:
    for ws in list(s.subscribers):          # copy: the set can change while we await
        try:
            await asyncio.wait_for(ws.send_text(text), timeout=2.0)
        except Exception:
            s.subscribers.discard(ws)


_last_stats: dict[str, float] = {}


@router.post("/{device_id}/frames")
async def post_frames(device_id: str, body: Frames, token: Optional[str] = None,
                      x_stream_token: Optional[str] = Header(None)):
    _require(token, x_stream_token)
    rows, warn = await accept(device_id, body)
    out = {"ok": True, "accepted": len(rows), "warn": warn}
    cfg = device_settings.cfg(device_id)
    if cfg:
        out["cfg"] = cfg        # buzzer volume / test sound, see app/device_settings.py
    return out


async def accept(device_id: str, body: Frames) -> tuple[list[list[float]], Optional[dict]]:
    """Ingest one batch: counters + QC, the fall-replay buffer, the sonar mapper, live subscribers."""
    s = _stream(device_id)
    recv = time.time()
    rows = s.ingest(body, recv)
    motion.feed(device_id, rows)
    warn = None
    if body.sonar and sonar_sink and rows:
        # mapper rows: [t_ms, ax, ay, az, gx, gy, gz, r1_cm, r2_cm]
        warn = await sonar_sink(device_id, [[r[1] / 1000.0, *r[2:8], *(r[8:10] or [-1, -1])] for r in rows])
    if s.subscribers:
        if rows:
            await _fanout(s, samples_event(device_id, rows, recv))
        if recv - _last_stats.get(device_id, 0) >= 1.0:
            _last_stats[device_id] = recv
            await _fanout(s, json.dumps({"event": "stats", "data": s.summary()}))
    return rows, warn


@router.get("/devices")
def list_streams(token: Optional[str] = None, x_stream_token: Optional[str] = Header(None)):
    _require(token, x_stream_token)
    return sorted((s.summary() for s in streams.values()), key=lambda d: -(d["last_recv"] or 0))


@router.websocket("/live/{device_id}")
async def live(websocket: WebSocket, device_id: str, token: Optional[str] = None):
    if not _check_token(token):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    s = _stream(device_id)
    s.subscribers.add(websocket)
    await websocket.send_text(json.dumps({"event": "stats", "data": s.summary()}))
    try:
        while True:
            await websocket.receive_text()   # client keepalives; content ignored
    except WebSocketDisconnect:
        pass
    finally:
        s.subscribers.discard(websocket)

"""HTTP API for EchoStep sonar mapping. Mounted by app.main."""
from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Awaitable, Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .mapper import Session
from .sim import Walk, generate

DATA_DIR = Path(os.environ.get("LIFELINE_DATA", Path(__file__).resolve().parents[2] / "data"))
DEMO_ID = "echostep-demo"

router = APIRouter(prefix="/sonar", tags=["sonar"])
sessions: dict[str, Session] = {}
_broadcast: Callable[[str, dict], Awaitable[None]] | None = None
_alert: Callable[[dict], Awaitable[None]] | None = None
_last_event: dict[str, float] = {}
_demo_task: asyncio.Task | None = None


def set_broadcaster(fn):
    global _broadcast
    _broadcast = fn


def set_alerter(fn):
    """fn(info) raises a caregiver alert; info has device_id, peak_g, label."""
    global _alert
    _alert = fn


async def check_once(now: float | None = None) -> list[dict]:
    raised = []
    for s in list(sessions.values()):
        info = s.check_after_stumble(now)
        if info:
            raised.append(info)
            if _alert is not None:
                await _alert(info)
    return raised


async def fall_watch_loop():
    while True:
        await asyncio.sleep(2)
        try:
            await check_once()
        except Exception as e:  # never let the watcher die
            print(f"[sonar] fall watch: {e}")


class Frames(BaseModel):
    samples: list[list[float]] = Field(default_factory=list, max_length=2000)


def _path(device_id: str) -> Path:
    return DATA_DIR / f"sonar_{''.join(c for c in device_id if c.isalnum() or c in '-_')}.json"


def load_all():
    if not DATA_DIR.exists():
        return
    for f in DATA_DIR.glob("sonar_*.json"):
        try:
            s = Session.from_json(json.loads(f.read_text()))
            sessions[s.device_id] = s
        except Exception as e:  # corrupt map should not stop the relay
            print(f"[sonar] skip {f.name}: {e}")


def save(s: Session):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _path(s.device_id).with_suffix(".tmp")
    tmp.write_text(json.dumps(s.to_json()))
    tmp.replace(_path(s.device_id))
    s.dirty = False


async def autosave_loop():
    while True:
        await asyncio.sleep(10)
        for s in list(sessions.values()):
            if s.dirty:
                await asyncio.to_thread(save, s)


def session(device_id: str, create: bool = False) -> Session:
    if device_id not in sessions:
        if not create:
            raise HTTPException(404, "no sonar map for this device yet")
        sessions[device_id] = Session(device_id)
    return sessions[device_id]


async def _emit(s: Session, warn: dict | None):
    if _broadcast is None:
        return
    now = time.time()
    if warn is None and now - _last_event.get(s.device_id, 0) < 0.2:   # <= 5 Hz
        return
    _last_event[s.device_id] = now
    await _broadcast("sonar", {"device_id": s.device_id, "pose": s.pose(), "stats": s.stats(),
                               "warning": warn or s.live_warning(), "gait": s.gait()})


async def ingest(device_id: str, rows: list[list[float]]) -> dict | None:
    s = session(device_id, create=True)
    warn = s.ingest(rows)
    await _emit(s, warn)
    return warn


@router.post("/{device_id}/frames")
async def post_frames(device_id: str, body: Frames):
    warn = await ingest(device_id, body.samples)
    s = sessions[device_id]
    return {"warn": warn, "steps": s.nav.steps, "ready": s.nav.ready}


@router.get("")
def list_maps():
    return [{"device_id": s.device_id, "steps": s.nav.steps, "points": len(s.map.occupied()),
             "updated_at": s.snapshot()["updated_at"]} for s in sessions.values()]


@router.get("/{device_id}/gait")
def get_gait(device_id: str):
    """Walking speed, cadence, stride length, stride-time variability, stumbles and a fall-risk band."""
    s = session(device_id)
    return {"device_id": device_id, "steps": s.nav.steps, "distance_m": round(s.nav.distance, 2),
            "gait": s.gait()}


@router.get("/{device_id}/map")
def get_map(device_id: str):
    return session(device_id).snapshot()


@router.post("/{device_id}/reset")
async def reset(device_id: str):
    sessions[device_id] = Session(device_id)
    _path(device_id).unlink(missing_ok=True)
    await _emit(sessions[device_id], None)
    return {"ok": True}


@router.post("/{device_id}/baseline")
def baseline(device_id: str):
    s = session(device_id)
    s.map.baseline = set(s.map.occupied())
    s.map.version += 1
    s.dirty = True
    return {"ok": True, "voxels": len(s.map.baseline)}


@router.post("/{device_id}/demo")
async def demo(device_id: str, laps: int = 5, speed: float = 1.0, stumble: bool = False):
    """Stream a simulated walk into this device's map in real time (default device: echostep-demo).

    Laps 1-2 map the room, then the map is saved as the baseline and a laundry basket appears by
    the lane, so laps 3-5 show a "New object" hazard and the trip warning.
    stumble=true ends the walk with a trip and the shoe lying still: 30 s later the caregiver gets a
    "possible fall" alert (the shoe-mode fall check)."""
    global _demo_task
    if _demo_task and not _demo_task.done():
        _demo_task.cancel()
    s = Session(device_id)
    sessions[device_id] = s

    baseline_at = Walk(laps).lap_end(2) if laps >= 3 else None

    async def run():
        rows = await asyncio.to_thread(lambda: list(generate(laps, new_object_after=baseline_at, stumble=stumble)))
        based = baseline_at is None
        for i in range(0, len(rows), 10):
            if not based and rows[i][0] / 1000 >= baseline_at:
                s.map.baseline = set(s.map.occupied())
                s.map.version += 1
                based = True
            await ingest(device_id, rows[i:i + 10])
            await asyncio.sleep(0.1 / max(speed, 0.1))
        await _emit(s, None)

    _demo_task = asyncio.create_task(run())
    return {"ok": True, "device_id": device_id}

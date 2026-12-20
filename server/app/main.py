from __future__ import annotations

import asyncio
import json
import os
from datetime import timedelta

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .models import (AckIn, Alert, AlertIn, Device, Heartbeat, PushRegistration,
                     ResolveIn, VolumeIn, now)
from .notifier import Notifier
from .sonar import api as sonar
from . import device_settings, motion, stream

app = FastAPI(title="EchoStep Relay", version="0.1.0")

alerts: dict[str, Alert] = {}
clips: dict[str, dict] = {}          # alert id -> fall replay clip (app/motion.py)
devices: dict[str, Device] = {}
notifier = Notifier()
sockets: set[WebSocket] = set()
OFFLINE_AFTER = timedelta(minutes=3)
app.include_router(sonar.router)
app.include_router(stream.router)
stream.sonar_sink = sonar.ingest
# The Research Studio may be served from another origin (e.g. Vercel). Comma-separated list.
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("LIFELINE_CORS_ORIGINS", "*").split(","),
                   allow_methods=["GET", "POST"], allow_headers=["*"])


async def broadcast(event: str, data: dict):
    msg = json.dumps({"event": event, "data": data}, default=str)
    dead = []
    for ws in list(sockets):   # copy: the set can change while we await
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        sockets.discard(ws)


sonar.set_broadcaster(broadcast)


async def _sonar_fall(info: dict):
    """Shoe-mode fall check: a stumble then no steps for 30 s becomes a normal caregiver alert."""
    await create_alert(AlertIn(device_id=info["device_id"], kind="fall", peak_g=info.get("peak_g")))


sonar.set_alerter(_sonar_fall)


@app.on_event("startup")
async def _sonar_startup():
    sonar.load_all()
    device_settings.load()
    asyncio.create_task(sonar.autosave_loop())
    asyncio.create_task(sonar.fall_watch_loop())


@app.on_event("shutdown")
def _sonar_shutdown():
    for s in sonar.sessions.values():
        if s.dirty:
            sonar.save(s)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/devices/{device_id}/heartbeat", response_model=Device)
async def heartbeat(device_id: str, hb: Heartbeat):
    if hb.volume is not None:
        device_settings.reported[device_id] = hb.volume
    d = Device(device_id=device_id, last_seen=now(), battery_pct=hb.battery_pct, zone=hb.zone,
               steps=hb.steps, stride_s=hb.stride_s, obstacle_alerts=hb.obstacle_alerts,
               volume=hb.volume, cfg=device_settings.cfg(device_id))
    devices[device_id] = d
    await broadcast("device", d.model_dump(mode="json"))
    return d


@app.get("/devices", response_model=list[Device])
def list_devices():
    for d in devices.values():
        d.online = now() - d.last_seen < OFFLINE_AFTER
    return list(devices.values())


@app.post("/alerts", response_model=Alert, status_code=201)
async def create_alert(body: AlertIn):
    a = Alert(**body.model_dump())
    alerts[a.id] = a
    if a.kind == "fall":
        _attach_motion(a)
    await asyncio.gather(notifier.alert(a), broadcast("alert", a.model_dump(mode="json")))
    if a.kind == "fall" and (a.motion is None or a.motion["post_s"] < motion.POST_S - 0.5):
        # The impact is too recent to have the after-part yet (e.g. a fast simulated alert): retry shortly.
        asyncio.create_task(_late_motion(a.id))
    return a


def _attach_motion(a: Alert) -> bool:
    clip = motion.capture(a.device_id)
    if not clip:
        return False
    clips[a.id] = clip
    a.motion = clip["summary"]
    return True


async def _late_motion(alert_id: str):
    for _ in range(4):
        await asyncio.sleep(2.0)
        a = alerts.get(alert_id)
        if a is None:
            return
        if _attach_motion(a) and a.motion["post_s"] >= motion.POST_S - 0.5:
            break
    a = alerts.get(alert_id)
    if a is not None and a.motion is not None:
        await broadcast("alert", a.model_dump(mode="json"))


@app.get("/alerts/{alert_id}/motion")
def alert_motion(alert_id: str):
    """Fall replay for the apps' 3D view: device rotation, |a| and tilt from 3 s before to 5 s after impact."""
    get_alert(alert_id)
    if alert_id not in clips:
        raise HTTPException(404, "no motion recorded for this alert (the device was not streaming)")
    return clips[alert_id]


DEMO_DEVICE = "demo-pendant"
_demo = {"idx": 0, "t_us": 0, "running": False}


@app.post("/alerts/demo-fall")
async def demo_fall(direction: str = "forward", device_id: str = DEMO_DEVICE):
    """SIMULATED fall for demos with no hardware: streams ~10 s of synthetic IMU data for `device_id`
    in real time (so a recorder or the Studio sees it live), then raises a fall alert marked
    source="simulated". Never use the result as training data."""
    if direction not in motion.FALL_AXES:
        raise HTTPException(422, f"direction must be one of {sorted(motion.FALL_AXES)}")
    if _demo["running"]:
        raise HTTPException(409, "a demo fall is already running")
    _demo["running"] = True
    asyncio.create_task(_run_demo_fall(direction, device_id))
    return {"ok": True, "device_id": device_id, "direction": direction, "alert_in_s": 7}


async def _run_demo_fall(direction: str, device_id: str):
    try:
        rows = motion.synth_fall(direction)
        motion.buffers.pop(device_id, None)     # never replay an earlier demo's impact
        boot = 0xDE30
        batch = 20
        for i in range(0, len(rows), batch):
            out = []
            for r in rows[i:i + batch]:
                _demo["idx"] += 1
                _demo["t_us"] += 10_000
                out.append([_demo["idx"], _demo["t_us"], *r[1:7]])
            await stream.accept(device_id, stream.Frames(imu="simulated", boot=boot, samples=out))
            if i == 660:        # ~2.4 s after the impact (row 420): raise the alert like a device would
                peak = max((r[1] ** 2 + r[2] ** 2 + r[3] ** 2) ** 0.5 for r in rows)
                await create_alert(AlertIn(device_id=device_id, kind="fall", peak_g=round(peak, 2),
                                           source="simulated", confidence="low"))
            await asyncio.sleep(batch / 100)
    finally:
        _demo["running"] = False


@app.get("/alerts", response_model=list[Alert])
def list_alerts(status: str | None = None):
    items = sorted(alerts.values(), key=lambda a: a.created_at, reverse=True)
    return [a for a in items if status is None or a.status == status]


@app.get("/alerts/{alert_id}", response_model=Alert)
def get_alert(alert_id: str):
    if alert_id not in alerts:
        raise HTTPException(404, "alert not found")
    return alerts[alert_id]


@app.post("/alerts/{alert_id}/ack", response_model=Alert)
async def ack_alert(alert_id: str, body: AckIn):
    a = get_alert(alert_id)
    if a.status == "open":
        a.status = "acknowledged"
        a.acknowledged_by = body.caregiver
        await broadcast("alert", a.model_dump(mode="json"))
    return a


@app.post("/alerts/{alert_id}/resolve", response_model=Alert)
async def resolve_alert(alert_id: str, body: ResolveIn):
    a = get_alert(alert_id)
    a.status = "resolved"
    a.resolved_note = body.note
    await broadcast("alert", a.model_dump(mode="json"))
    return a


@app.get("/devices/{device_id}/settings")
def get_settings(device_id: str):
    return device_settings.get(device_id)


@app.post("/devices/{device_id}/volume")
def set_volume(device_id: str, body: VolumeIn):
    """Buzzer volume 0-100. Reaches the device with its next stream batch (~0.2 s) or heartbeat."""
    return device_settings.set_volume(device_id, body.volume)


@app.post("/devices/{device_id}/test-sound")
def test_sound(device_id: str):
    """Ask the device to play its test beeps once, at its current volume."""
    return device_settings.request_test(device_id)


@app.post("/push/register")
def register_push(body: PushRegistration):
    notifier.register(body.token, body.caregiver)
    return {"registered": True}


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    sockets.add(websocket)
    try:
        while True:
            await websocket.receive_text()  # keepalive pings
    except WebSocketDisconnect:
        sockets.discard(websocket)

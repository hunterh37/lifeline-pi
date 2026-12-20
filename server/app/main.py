from __future__ import annotations

import asyncio
import json
import os
from datetime import timedelta

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .models import (AckIn, Alert, AlertIn, Device, Heartbeat, PushRegistration,
                     ResolveIn, now)
from .notifier import Notifier
from .sonar import api as sonar
from . import stream

app = FastAPI(title="Lifeline Relay", version="0.1.0")

alerts: dict[str, Alert] = {}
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
    d = Device(device_id=device_id, last_seen=now(), battery_pct=hb.battery_pct, zone=hb.zone,
               steps=hb.steps, stride_s=hb.stride_s, obstacle_alerts=hb.obstacle_alerts)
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
    await asyncio.gather(notifier.alert(a), broadcast("alert", a.model_dump(mode="json")))
    return a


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

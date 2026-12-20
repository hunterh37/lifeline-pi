# Lifeline

**A hackathon-built, Life Alert-style personal emergency response system.**
An ESP32 pendant detects falls and SOS presses, a small relay server fans out alerts, and an iOS caregiver app gets a push notification within seconds, with a live status feed and one-tap acknowledge / call. Strap the same ESP32 to a shoe with an HC-SR04 sonar and it becomes **EchoStep**: every step sweeps the room, the relay builds a 3D map of the home, and the shoe buzzes before you reach a trip hazard.

```
 ┌──────────────────────────┐   Wi-Fi or USB tether  ┌───────────────────┐    APNs push    ┌────────────────────┐
 │  ESP32-WROOM-32          │ ─────────────────────▶ │  Relay server     │ ──────────────▶ │  iOS caregiver app │
 │  MPU-6050: falls + steps │  heartbeat, alert,     │  FastAPI + WS     │   WebSocket     │  Alerts · 3D Map   │
 │  HC-SR04 x2: sonar map   │  IMU + sonar frames    │  sonar mapper     │ ◀────────────── │  ack / resolve     │
 │  SOS button, buzzer, LED │ ◀───────────────────── │  hazard rules     │                 └────────────────────┘
 └──────────────────────────┘  ack chime, trip buzz  └───────────────────┘
```

## Monorepo layout

| Path | What it is |
|------|-----------|
| [`esp32/`](esp32) | ESP32-WROOM-32 firmware (PlatformIO/Arduino): SOS, fall detection, relay alerts; EchoStep sonar + IMU streaming when HC-SR04s are wired. `make flash`. |
| [`server/`](server) | FastAPI relay: heartbeats, alerts, acknowledgements, WebSocket feed, push hook, **EchoStep sonar mapper**, and the USB serial bridge. |
| [`ios/`](ios) | SwiftUI caregiver app (XcodeGen project): Alerts, live 3D **Map**, Devices, Settings. |
| [`shared/`](shared) | JSON Schema for the alert/heartbeat contract. |
| [`hardware/`](hardware) | Bill of materials and the [wiring map](hardware/WIRING.md) (sonar 1 + 2, IMU, button, buzzer). |
| [`docs/`](docs) | Concept & planning PDFs (incl. [EchoStep shoe concept](docs/Lifeline-EchoStep-Shoe-Concept.pdf)) and their generators. |

## Quick start

```bash
make setup           # server venv + deps
make server          # relay on http://0.0.0.0:8000  (docs at /docs)
make demo            # no hardware: simulated EchoStep walk, watch the iPhone Map tab fill in
make flash           # build + flash the ESP32 (Wi-Fi optional: esp32/include/secrets.h)
make bridge          # ESP32 on USB -> relay, no Wi-Fi needed
make test            # relay + sonar tests, ESP32 fall-detector tests
make ios             # generate ios/Lifeline.xcodeproj with XcodeGen, then open it
```

In the iPhone app set **Settings → Relay server** to your laptop, e.g. `http://172.20.10.4:8000`.
Wiring for the ESP32, both sonars and the IMU: [`hardware/WIRING.md`](hardware/WIRING.md).

## Alert flow

1. **Trigger** — SOS button held 1 s, *or* the IMU sees free-fall → impact → stillness (pendant mode).
2. **Countdown** — 15 s of beeps + flashing LED. Press the button once to cancel a false alarm.
3. **Send** — the ESP32 POSTs the alert to the relay over Wi-Fi or the USB bridge (retries with backoff).
4. **Notify** — relay pushes to every paired caregiver (APNs) and broadcasts on the WebSocket.
5. **Acknowledge** — caregiver taps *I'm on it*; the device plays a "help is coming" chime.
6. **Resolve** — caregiver marks it resolved with a note; the event is kept in history.

## License

MIT

## EchoStep flow (shoe mode)

1. **Stream** — 100 Hz accel + gyro and ~16 Hz sonar pings go to `/sonar/{id}/frames`.
2. **Track** — the relay finds each foot-flat, zeroes the velocity (ZUPT) and integrates the stride.
3. **Map** — every echo becomes a point `p = x + R(o + r·u)` in a 5 cm voxel map, saved across restarts.
4. **Warn** — a mapped obstacle 0.2–0.9 m ahead buzzes the shoe twice and shows a banner in the app.
5. **Baseline** — save the map as "normal"; anything that appears later is flagged as a *new object*.

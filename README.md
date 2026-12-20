# Lifeline Pi

**A hackathon-built, Life Alert-style personal emergency response system.**
A Raspberry Pi pendant/hub detects falls and SOS presses, a small relay server fans out alerts, and an iOS caregiver app gets a push notification within seconds — with location, a live status feed, and one-tap acknowledge / call.

```
 ┌──────────────────────┐     HTTPS / JSON      ┌───────────────────┐    APNs push    ┌───────────────────┐
 │  Raspberry Pi device │ ───────────────────▶ │  Relay server     │ ──────────────▶ │  iOS caregiver app │
 │  IMU fall detection  │    heartbeat + alert  │  FastAPI + WS     │   WebSocket     │  SwiftUI           │
 │  SOS button, buzzer  │ ◀─────────────────── │  in-memory store  │ ◀────────────── │  ack / resolve     │
 │  LED, speaker, mic   │    ack → "help is     └───────────────────┘                 └───────────────────┘
 └──────────────────────┘    coming" chime
```

## Monorepo layout

| Path | What it is |
|------|-----------|
| [`device/`](device) | Python firmware for the Raspberry Pi (fall detection, SOS button, countdown/cancel, alert client). Runs in **simulator mode** on a laptop. |
| [`esp32/`](esp32) | ESP32-WROOM-32 pendant firmware (PlatformIO/Arduino): same alerts as the Pi, days of battery. `./esp32/flash.sh` to flash. |
| [`server/`](server) | FastAPI relay: device heartbeats, alerts, acknowledgements, WebSocket live feed, push-notification hook. |
| [`ios/`](ios) | SwiftUI caregiver app (XcodeGen project). |
| [`shared/`](shared) | JSON Schema for the alert/heartbeat contract shared by all three. |
| [`hardware/`](hardware) | Bill of materials (BOM.md / BOM.csv) and wiring guide. |
| [`docs/`](docs) | Concept & planning doc — [`Lifeline-Concept.pdf`](docs/Lifeline-Concept.pdf) — and its generator. |

## Quick start (no hardware needed)

```bash
make setup           # create venvs + install deps for device and server
make server          # start relay on http://localhost:8000  (docs at /docs)
make device-sim      # run the Pi firmware in simulator mode (press Enter = SOS, f = simulated fall)
make test            # run device + server unit tests
make ios             # generate ios/Lifeline.xcodeproj with XcodeGen, then open it
```

On a real Pi: see [`hardware/WIRING.md`](hardware/WIRING.md) and [`device/README.md`](device/README.md).

## Alert flow

1. **Trigger** — SOS button held 1 s, *or* the IMU sees free-fall → impact → stillness.
2. **Countdown** — 15 s of beeps + flashing LED. Press the button once to cancel a false alarm.
3. **Send** — device POSTs the alert to the relay (retries with backoff, queues offline).
4. **Notify** — relay pushes to every paired caregiver (APNs) and broadcasts on the WebSocket.
5. **Acknowledge** — caregiver taps *I'm on it*; the device plays a "help is coming" chime.
6. **Resolve** — caregiver marks it resolved with a note; the event is kept in history.

## License

MIT

# server/ — Relay (FastAPI)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Interactive API docs: http://localhost:8000/docs. For the demo, expose it with
`ngrok http 8000` (or deploy to Fly.io/Render) so the ESP32 and iPhone can both reach it, or
skip that and tether the ESP32 over USB with `make bridge` (see below).

| Method | Path | Who calls it |
|---|---|---|
| POST | `/devices/{id}/heartbeat` | ESP32, every 60 s |
| GET | `/devices` | iOS (online/battery) |
| POST | `/alerts` | ESP32, on SOS / fall |
| GET | `/alerts?status=open` | iOS |
| GET | `/alerts/{id}` | ESP32 polls for ack |
| POST | `/alerts/{id}/ack` | iOS "I'm on it" |
| POST | `/alerts/{id}/resolve` | iOS |
| POST | `/push/register` | iOS APNs token |
| GET | `/alerts/{id}/motion` | iOS/Mac: fall replay (rotation, \|a\|, tilt, 3 s before to 5 s after impact) |
| POST | `/alerts/demo-fall?direction=forward\|backward\|left\|right` | iOS/Mac: SIMULATED fall on `demo-pendant`, streamed live, then an alert |
| GET | `/devices/{id}/settings` | iOS/Mac: buzzer volume set + reported by the device |
| POST | `/devices/{id}/volume` / `test-sound` | iOS/Mac: buzzer volume 0-100 / play test beeps once |
| WS | `/ws` | iOS live feed (`alert`, `device`, `sonar` events) |
| POST | `/sonar/{id}/frames` | ESP32 shoe pod: IMU + sonar samples, returns trip warnings |
| GET | `/sonar` | iOS: devices with a map |
| GET | `/sonar/{id}/map` | iOS: point cloud, path, pose, hazards |
| POST | `/sonar/{id}/baseline` / `reset` | iOS: save the map as "normal" / start over |
| POST | `/sonar/{id}/demo` | iOS: simulated walk (laps 1-2 baseline, then a new object appears) |
| POST | `/stream/{id}/frames` | ESP32 / USB bridge: raw 100 Hz accel+gyro batches (research stream) |
| GET | `/stream/devices` | Research Studio: devices + rolling data-quality stats |
| WS | `/stream/live/{id}` | Research Studio: live samples |

## Research stream

Format and QC definitions are in [`app/stream.py`](app/stream.py). Shoe-mode batches (`"sonar": true`)
are also fed to the `/sonar` mapper. Environment:

- `LIFELINE_STREAM_TOKEN`: if set, `/stream/*` needs it (`X-Stream-Token` header or `?token=`).
  Put the same value in the firmware's `STREAM_TOKEN` and the Studio's Token box.
- `LIFELINE_CORS_ORIGINS`: comma-separated origins allowed to call the relay from a browser
  (default `*`), e.g. your Vercel Studio URL.

No board handy? `.venv/bin/python sim_stream.py --server http://localhost:8000` streams **synthetic**
data (walking-like motion and a scripted fall every 30 s); `--loss 0.05 --jitter-ms 3` exercises the QC
panel. It is for testing plumbing only: never train or evaluate on it.

## EchoStep sonar mapping (`app/sonar/`)

Foot-mounted dead reckoning (gyro + gravity attitude, step detection, zero-velocity updates that
remove drift every stride) gives the shoe pose; each HC-SR04 echo is projected as
`p = x + R(o + r·u)` into a 5 cm log-odds voxel map. Hazard rules: low obstacles (clutter), objects
that are new since the baseline, rug edges/thresholds and step-downs. Maps are saved under
`server/data/` and reloaded at start. `python -m app.sonar.sim` streams a simulated walk to a relay.

## Fall replay (`app/motion.py`)

Every research-stream batch also goes into a 45 s buffer per device. When a fall alert arrives (the
pendant sends it after its 15 s countdown, the shoe after 30 s still), the relay finds the latest hard
impact (>= 2.5 g) in that buffer and cuts 3 s before to 5 s after. A Mahony filter gives the device's
rotation relative to the start of the clip; the apps put it on a figure. It is the device's rotation,
not a body pose, and a dropped pendant looks the same. Drop height is free-fall time only, a rough figure.

## Device sound settings (`app/device_settings.py`)

The relay cannot call the device, so volume and test-sound requests ride on replies the device already
gets: `"cfg": {"vol": 0-100, "test": n}` in the stream-batch and heartbeat replies (the USB bridge
turns it into a `V vol test` line). Nothing is sent until an app sets something, so a relay restart
never resets the device's saved volume. `test` is only sent for 5 s after the button is pressed.
Settings are saved to `server/data/device_settings.json`.

## USB tether (`serial_bridge.py`)

With no Wi-Fi configured on the ESP32, `make bridge` (from the repo root) forwards its sonar frames,
alerts and heartbeats to the relay over the USB cable and sends trip warnings back to buzz the shoe.

Storage is in-memory (fine for a demo); swap in SQLite/Supabase for persistence.
Real APNs: set `APNS_KEY_PATH`, `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_TOPIC` and finish `notifier._send_apns`.

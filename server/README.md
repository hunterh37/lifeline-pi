# server/ — Relay (FastAPI)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Interactive API docs: http://localhost:8000/docs. For the demo, expose it with
`ngrok http 8000` (or deploy to Fly.io/Render) so the Pi and iPhone can both reach it.

| Method | Path | Who calls it |
|---|---|---|
| POST | `/devices/{id}/heartbeat` | Pi, every 60 s |
| GET | `/devices` | iOS (online/battery) |
| POST | `/alerts` | Pi, on SOS / fall |
| GET | `/alerts?status=open` | iOS |
| GET | `/alerts/{id}` | Pi polls for ack |
| POST | `/alerts/{id}/ack` | iOS "I'm on it" |
| POST | `/alerts/{id}/resolve` | iOS |
| POST | `/push/register` | iOS APNs token |
| WS | `/ws` | iOS live feed |
| POST | `/stream/{id}/frames` | ESP32 / USB bridge: raw 100 Hz accel+gyro batches (research stream) |
| GET | `/stream/devices` | Research Studio: devices + rolling data-quality stats |
| WS | `/stream/live/{id}` | Research Studio: live samples |

### Research stream

Format and QC definitions are in [`app/stream.py`](app/stream.py). Shoe-mode batches (`"sonar": true`)
are also fed to the `/sonar` mapper. Environment:

- `LIFELINE_STREAM_TOKEN`: if set, `/stream/*` needs it (`X-Stream-Token` header or `?token=`).
  Put the same value in the firmware's `STREAM_TOKEN` and the Studio's Token box.
- `LIFELINE_CORS_ORIGINS`: comma-separated origins allowed to call the relay from a browser
  (default `*`), e.g. your Vercel Studio URL.

No board handy? `.venv/bin/python sim_stream.py --server http://localhost:8000` streams **synthetic**
data (walking-like motion and a scripted fall every 30 s); `--loss 0.05 --jitter-ms 3` exercises the QC
panel. It is for testing plumbing only: never train or evaluate on it.

Storage is in-memory (fine for a demo); swap in SQLite/Supabase for persistence.
Real APNs: set `APNS_KEY_PATH`, `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_TOPIC` and finish `notifier._send_apns`.

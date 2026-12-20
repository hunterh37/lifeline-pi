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

Storage is in-memory (fine for a demo); swap in SQLite/Supabase for persistence.
Real APNs: set `APNS_KEY_PATH`, `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_TOPIC` and finish `notifier._send_apns`.

# Live relay

**https://options-larger-wax-device.trycloudflare.com**

Started 2026-12-20 21:15 UTC from Hunter's Mac (Cloudflare quick tunnel to the relay on port 8000).
Kept up for about 8 hours: the Mac is held awake while the tunnel runs and a watchdog restarts
the relay if it stops. The link changes if the tunnel or the Mac restarts; this file gets the new one.

| Use | Where |
|---|---|
| Research Studio | `cd studio && npm install && npm run dev` (defaults to this link via `studio/.env.development` / `.env.production`), or paste it in the page header |
| Health | https://options-larger-wax-device.trycloudflare.com/health |
| Live IMU devices + QC | https://options-larger-wax-device.trycloudflare.com/stream/devices |
| Live samples (WebSocket) | `wss://options-larger-wax-device.trycloudflare.com/stream/live/esp32-pendant-001` |
| API docs | https://options-larger-wax-device.trycloudflare.com/docs |
| iPhone app | Settings → Relay server |

Device online now: `esp32-pendant-001`, **BMI160** (FIFO, ±16 g / ±2000 °/s), ~101 Hz over Wi-Fi.

No access token is set: anyone with this link can read the stream and post alerts. Don't share it publicly.

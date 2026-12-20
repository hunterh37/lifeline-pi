# studio/ — Lifeline Research Studio (web)

Live view of the raw IMU stream that devices send to the relay, with a data-quality panel.
Milestone 1 of the Studio: live plots + QC. Recording, participant/form-factor metadata and labeling
come next; training (PyTorch) runs on a computer, not in the browser.

```bash
cd studio
npm install
npm run dev          # http://localhost:5173
npm test             # unit tests (buffer, QC rules)
npm run build        # static site in dist/ (deploys to Vercel as-is)
```

**Requirements:** Node 18, 20 or 22+ (any minor version). The toolchain is pinned to Vite 6 on purpose:
Vite 8 needs Node 22.12+, and on older Node npm silently skips its native binary, so the dev server crashes.

**Relay address:** the default comes from `studio/.env.development` (the current live link is in
[`RELAY.md`](../RELAY.md) and changes when the tunnel restarts). To use another relay, type it in the page
header and press Connect; that choice is saved in this browser and wins over the default, so if the page
still shows an old link after the tunnel changed, paste the new one. Or set it when starting:
bash `VITE_RELAY_URL=http://localhost:8000 npm run dev`, PowerShell
`$env:VITE_RELAY_URL="http://localhost:8000"; npm run dev`.

**Windows PowerShell:** `npm run dev -- --port 5174` drops the `--`; use `npm.cmd run dev -- --port 5174`.

## Where the data comes from

```
ESP32 --HTTP POST /stream/{id}/frames--> relay --WS /stream/live/{id}--> Studio (this page)
        (or USB: serial_bridge.py)              GET /stream/devices
```

The Studio and the device never need to share a network: both only talk to the relay. If the Studio is
served over https (Vercel), the relay must be https too (browsers block `ws://` from https pages): put
the relay behind `ngrok http 8000` or a Cloudflare tunnel and enter that https URL.

## Reading the QC panel

| Check | Meaning | Thresholds (first-pass engineering choices, not standards) |
|---|---|---|
| Sample rate | device-clock rate, last 5 s | OK within ±2 Hz of 100, check within ±5 |
| Lost samples | gaps in the device's acquisition counter (sensor FIFO overflow, device buffer overflow, network) | check ≥ 0.1 %, problem ≥ 1 % |
| Clipped | samples at ≥ 99.5 % of full scale (±16 g / ±2000 °/s) | any clipping is flagged |
| Timing jitter / late | spread of sample spacing; share of gaps > 15 ms | only graded for **polled** IMUs |

**BMI160 (FIFO) timestamps are reconstructed**: samples are clocked by the sensor at 100 Hz; the firmware
stamps the newest FIFO frame with the read time and spaces earlier ones by a running estimate of the
sensor's ODR period. Jitter figures then describe that reconstruction, not acquisition, so the panel
shows them as info only. Polled IMUs (LSM6DS3, MPU-6050) carry the real read time.

Gaps in the plotted lines are lost samples. They are not interpolated.

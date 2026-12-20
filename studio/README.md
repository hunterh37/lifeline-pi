# studio/ — EchoStep Research Studio (web)

Live view of the raw IMU stream that devices send to the relay, with a data-quality panel, plus a
session recorder: laptop camera with the person obfuscated, pose tracking, live activity labels, and a
saved bundle per recording. Training (PyTorch) runs on a computer, not in the browser, and comes next.

```bash
cd studio
npm install
npm run dev          # http://localhost:5173
npm test             # unit tests (buffer, QC rules, recorder, clock alignment, bundle, obfuscation)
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
| Acceleration at rest | \|a\| in the stillest second of the last 5 s: gravity must read about 1 g | OK 0.9 to 1.1 g, check 0.8 to 1.2 g, problem outside; "not still" while the device keeps moving |
| Timing jitter / late | spread of sample spacing; share of gaps > 15 ms | only graded for **polled** IMUs |

**BMI160 (FIFO) timestamps are reconstructed**: samples are clocked by the sensor at 100 Hz; the firmware
stamps the newest FIFO frame with the read time and spaces earlier ones by a running estimate of the
sensor's ODR period. Jitter figures then describe that reconstruction, not acquisition, so the panel
shows them as info only. Polled IMUs (LSM6DS3, MPU-6050) carry the real read time.

**Acceleration at rest is the scale check.** Sample rate and loss look perfect even when the sensor's
range setting does not match the firmware's scale. That happened: a BMI160 left at ±2 g under a ±16 g
scale reads 8 g at rest and saturates at a real 2 g. A still device must read about 1 g; if this row
shows a problem, do not use the data and restart or reflash the device. "Still" is judged relative to
the signal (spread ≤ 4 % of the median), so the check also works when the scale is wrong. To see it
fire without a board: `python server/sim_stream.py --accel-scale 8`.

Gaps in the plotted lines are lost samples. They are not interpolated.

## Recording a session (camera + IMU)

1. Pick the streaming device on the left. Press **Start camera** and allow the camera in the browser.
2. Enter a **participant code** (P01, P02 … never a name), the form factor and where the device is worn.
3. **Start recording** and have the participant stand still for two seconds first (the report uses a
   still second to check the accelerometer scale). Click a label button or press its key when an activity starts; it runs until the
   next label or **No label** (`0`). Press `M` at a sync gesture (see below). **Stop and save** downloads
   one zip to the browser's downloads folder.

Keep the Studio tab visible while recording (a hidden tab's camera loop is throttled by the browser),
and keep **one person** in the camera view.

### What the camera does and does not keep

- The raw camera picture stays in the tab's memory. It is never shown, recorded or sent anywhere. No
  sound is requested. Nothing from the camera goes to the relay.
- **Pixelated, head covered** (default): the whole frame is reduced to a 40-cell-wide grid, the tracked
  person's head is covered by a solid block, and the skeleton is drawn on top. The whole frame is
  pixelated, not just the person, so a missed detection cannot leak a sharp image; in frames where no
  pose is found the grid drops to 16 cells wide.
- **Skeleton only**: no camera pixels at all.
- This is **obfuscation, not anonymization**. In pixelated mode body shape, skin and clothing colors and
  the room are still visible, a second person in view gets no head cover (only one pose is tracked), and
  the saved pose track includes coarse face landmarks (nose, eyes, ears, mouth corners).
- Pose tracking is [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
  ("full" model, see `public/models/README.md`), running in the browser. Its model card names more than
  one person in view, people more than 4 m from the camera and a hidden head as limits. The model file is in `public/models/` and the WebAssembly
  runtime is copied from `node_modules` by `scripts/copy-mediapipe-wasm.mjs` before `npm run dev` /
  `npm run build`, so nothing is fetched from a CDN at run time. If the camera view is slow, switch
  **Pose engine** between GPU and CPU.

### Labels

Three groups (`src/session/labels.ts`): **activities** with the device worn (stand, walk, stairs, sit
down, sit, lie down, lie, bend, jump), **falls** with the device worn (forward, backward, sideways,
slump), and **device only** (dropped, thrown, put on / take off). Device-only is its own group on
purpose: a dropped pendant shows a free fall and an impact just like a fall, and the model has to learn
the difference. Labels clicked live carry the operator's reaction time at both edges; time outside
segments is unlabeled and should be excluded from training.

### The session bundle

`<participant>_<form-factor>_<UTC time>.zip` holds one folder with:

| File | Content |
|---|---|
| `session.json` | participant code, form factor, placement, device, clock alignment, camera settings, **QC report** |
| `imu.csv` | one row per sample: `idx, t_us, clock_segment, t_host_ms, ax_g ay_g az_g, gx_dps gy_dps gz_dps` |
| `imu_batches.csv` | one row per network batch (raw material to redo the clock alignment) |
| `pose.csv` | one row per camera frame: 33 landmarks x (`x, y, z, visibility`), `found = 0` when no person was found |
| `labels.csv` | `label, group, target, device_worn, t_start_host_ms, t_end_host_ms, duration_s, source` |
| `markers.csv` | sync marks |
| `video.webm` | the obfuscated view (optional) |

All `t_host_ms` values are epoch milliseconds on the recording computer's clock. `imu.csv` can begin a
little before the start and run a little past the stop (batches in flight are kept); trim with
`t_start_host_ms` / `t_stop_host_ms` from `session.json`. Lost samples are missing rows, not filled in.
The IMU rate is close to but not exactly 100 Hz: resample to a uniform grid before training.

### Camera / IMU time alignment: what it is and what it is not

Camera frames are stamped with the camera's capture time and label clicks with the browser's event
time. IMU samples carry the device clock, which is mapped to the computer clock with a one-way
**minimum-delay filter** (`src/session/clock.ts`): the batch that arrived fastest defines the offset.
Arrival times are taken in a Web Worker so a busy page cannot delay them. Limits:

- IMU times are **late by the network delay of the fastest batch** (Wi-Fi + relay + tunnel), which this
  method cannot measure. Expect roughly 0.1 to 0.3 s through a tunnel.
- No drift correction. The report shows the change between the first and last third of the recording.
- BMI160 sample times are themselves reconstructed on the device (see below).
- It is **not verified by a sync event** yet. Do a sync gesture at the start and end of each recording
  (for example three firm taps on the device in view of the camera, pressing `M`) so recordings can be
  aligned exactly once the review screen exists.

### Reading the recording quality report

| Check | Flagged when (first-pass engineering choices, not standards) |
|---|---|
| IMU lost samples | check ≥ 0.1 %, problem ≥ 1 % |
| IMU sample rate | outside ±2 Hz of 100 (check), ±5 Hz (problem) |
| IMU clipped samples | any sample at ≥ 99.5 % of full scale |
| Acceleration at rest | stillest second outside 0.9 to 1.1 g (check), outside 0.8 to 1.2 g (problem); check when the recording has no still second |
| IMU coverage | sensor data covers < 95 % of the recording (check), < 80 % (problem) |
| Device restarts | any (problem): the device clock restarted mid-recording |
| Camera / IMU alignment | 90th-percentile extra delay > 300 ms, or fewer than 10 batches |
| Camera frame rate | < 20 fps (check), < 10 fps (problem) |
| Longest camera gap | > 200 ms (check), > 1 s (problem) |
| Pose found | < 90 % of frames (check), < 50 % (problem) |
| Labeled time | 0 % |

"Pose found" and landmark visibility are the tracker's own confidence, **not measured accuracy**. Pose
trackers are known to be weaker for people lying on the floor and in unusual poses, which is exactly
what a fall looks like; that has not been measured in this setup.

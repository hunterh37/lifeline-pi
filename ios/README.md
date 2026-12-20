# ios/ — Caregiver app (SwiftUI, iOS 17+)

```bash
brew install xcodegen
xcodegen generate && open Lifeline.xcodeproj
```

Set **Settings → Relay server** to your laptop's LAN IP (e.g. `http://192.168.1.20:8000`) or the ngrok URL.

- **Alerts** — live list over WebSocket, haptic on new alert, pull to refresh.
- **Alert detail** — impact g, battery, map (if the device sent GPS), *I'm on it*, *Call 911*, resolve with note.
- **Fall replay (3D)** — when a fall alert arrives, a sheet opens on top of any tab (iPhone and Mac) and
  replays the fall: a figure turned by the pendant's rotation, the head's path coloured before / falling /
  impact / after, |a| over time, and impact g, free-fall time, rough drop, final posture, still after.
  The same replay is on the alert's detail page. The relay cuts it from the device's research stream
  (`GET /alerts/{id}/motion`); a device that was not streaming has no replay.
- **Record** — record demo data and demo falls from any device on the research stream: live 3D pose and
  |a|, the Research Studio's label set and keys (1-9, Q W E R, A S D, 0 = no label, M = sync), note
  markers, and an automatic marker when the relay raises an alert for that device. **Stop and save**
  writes a `lifeline.session/1` bundle (same files as the Studio, without camera/pose) to
  `Documents/Lifeline Sessions`. **Simulate a fall** (toolbar) streams a SIMULATED fall from the relay's
  `demo-pendant` and raises an alert, for demos with no hardware. Never train on it.
- **Devices** — heartbeat / online / battery / buzzer volume. Expand a device for its **volume slider and
  Test sound** (also on the Record tab). The device gets the change within ~0.2 s while streaming, or at
  its next heartbeat, and keeps it across restarts. The SOS / fall countdown never goes below 25%.
- Push: registers for APNs and sends the token to `/push/register` (needs a paid dev account + `.p8` key on the server).

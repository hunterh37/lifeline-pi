# ios/ — Caregiver app (SwiftUI, iOS 17+)

```bash
brew install xcodegen
xcodegen generate && open Lifeline.xcodeproj
```

Set **Settings → Relay server** to your laptop's LAN IP (e.g. `http://192.168.1.20:8000`) or the ngrok URL.

- **Alerts** — live list over WebSocket, haptic on new alert, pull to refresh.
- **Alert detail** — impact g, battery, map (if the device sent GPS), *I'm on it*, *Call 911*, resolve with note.
- **Devices** — Pi heartbeat / online / battery.
- Push: registers for APNs and sends the token to `/push/register` (needs a paid dev account + `.p8` key on the server).

#!/usr/bin/env bash
# Full Wi-Fi test: write secrets.h for the network this Mac is on, flash, and watch the ESP32
# check in with the relay over Wi-Fi (no USB bridge).
#   WIFI_PASSWORD=... ./esp32/wifi_test.sh            # SSID = the Mac's current Wi-Fi
#   WIFI_SSID=... WIFI_PASSWORD=... RELAY_URL=http://<mac-ip>:8000 ./esp32/wifi_test.sh
set -euo pipefail
cd "$(dirname "$0")"
: "${WIFI_PASSWORD:?set WIFI_PASSWORD}"
SSID="${WIFI_SSID:-$(ipconfig getsummary en0 | awk -F' : ' '/ SSID/{print $2}')}"
# macOS hides the SSID from scripts (prints "<redacted>"); an iPhone hotspot is named after the phone
if [ -z "$SSID" ] || [ "$SSID" = "<redacted>" ]; then
  SSID="$(xcrun devicectl list devices 2>/dev/null | awk '/available \(paired\).*iPhone/ {print $1; exit}')"
  [ -n "$SSID" ] || { echo "Can't read the Wi-Fi name: pass WIFI_SSID=..."; exit 1; }
  echo "SSID hidden by macOS; using the paired iPhone's name as the hotspot SSID"
fi
IP="$(ipconfig getifaddr en0)"
RELAY="${RELAY_URL:-http://$IP:8000}"
DEVICE="${DEVICE_ID:-esp32-pendant-001}"
PORT="$(ls /dev/cu.usbserial-* /dev/cu.SLAB_USBtoUART /dev/cu.wchusbserial* 2>/dev/null | head -1 || true)"

esc() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
umask 077
cat > include/secrets.h <<EOF
#pragma once
#define WIFI_SSID     "$(esc "$SSID")"
#define WIFI_PASSWORD "$(esc "$WIFI_PASSWORD")"
#define RELAY_URL     "$RELAY"
#define DEVICE_ID     "$DEVICE"
EOF
echo "secrets.h written for SSID (${#SSID} chars), relay $RELAY"

curl -fsS "$RELAY/health" >/dev/null || { echo "Relay not reachable at $RELAY: run 'make server'"; exit 1; }
pkill -f serial_bridge.py 2>/dev/null || true          # the test must not go through USB
pio run -e esp32dev -t upload --upload-port "$PORT" | tail -3

echo "Waiting for the ESP32 to join Wi-Fi and check in..."
before="$(curl -fsS "$RELAY/devices" | python3 -c "import json,sys;print(next((d['last_seen'] for d in json.load(sys.stdin) if d['device_id']=='$DEVICE'),''))")"
for i in $(seq 1 45); do
  sleep 2
  now="$(curl -fsS "$RELAY/devices" | python3 -c "import json,sys;print(next((d['last_seen'] for d in json.load(sys.stdin) if d['device_id']=='$DEVICE'),''))")"
  if [ -n "$now" ] && [ "$now" != "$before" ]; then
    echo "PASS: $DEVICE checked in over Wi-Fi at $now"
    steps="$(curl -fsS "$RELAY/sonar/$DEVICE/map" 2>/dev/null | python3 -c "import json,sys;m=json.load(sys.stdin);print(m['stats'])" 2>/dev/null || true)"
    [ -n "$steps" ] && echo "Sonar stream: $steps"
    exit 0
  fi
done
echo "FAIL: no Wi-Fi check-in in 90 s. Serial log:"
timeout 8 pio device monitor -p "$PORT" -b 115200 --quiet 2>/dev/null | head -20 || true
echo "Check: 2.4 GHz network (iPhone hotspot: turn on Maximize Compatibility), password, and that $RELAY is reachable from the hotspot."
exit 1

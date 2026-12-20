#!/usr/bin/env bash
# Build, flash and open the serial monitor. Usage: ./flash.sh [port]
set -euo pipefail
cd "$(dirname "$0")"
[ -f include/secrets.h ] || { cp include/secrets.example.h include/secrets.h; echo "Created include/secrets.h: edit Wi-Fi + relay URL, then re-run."; exit 1; }
PORT="${1:-$(ls /dev/cu.usbserial-* /dev/cu.SLAB_USBtoUART /dev/cu.wchusbserial* /dev/cu.usbmodem* 2>/dev/null | head -1 || true)}"
[ -n "$PORT" ] || { echo "No ESP32 serial port found. Plug it in with a DATA USB cable (see README)."; exit 1; }
echo "Flashing via $PORT (hold BOOT if it says 'Failed to connect')"
pio run -e esp32dev -t upload --upload-port "$PORT"
pio device monitor -p "$PORT" -b 115200

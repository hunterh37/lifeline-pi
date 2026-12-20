#!/usr/bin/env bash
# Build, flash and open the serial monitor. Usage: ./flash.sh [port]
set -euo pipefail
cd "$(dirname "$0")"
# include/secrets.h (Wi-Fi + relay URL) is optional: without it the board talks to the relay over
# USB through `make bridge`.
[ -f include/secrets.h ] || echo "No include/secrets.h: building for the USB tether (make bridge). For Wi-Fi: cp include/secrets.example.h include/secrets.h"
PORT="${1:-$(ls /dev/cu.usbserial-* /dev/cu.SLAB_USBtoUART /dev/cu.wchusbserial* /dev/cu.usbmodem* 2>/dev/null | head -1 || true)}"
[ -n "$PORT" ] || { echo "No ESP32 serial port found. Plug it in with a DATA USB cable (see README)."; exit 1; }
echo "Flashing via $PORT (hold BOOT if it says 'Failed to connect')"
pio run -e esp32dev -t upload --upload-port "$PORT"
pio device monitor -p "$PORT" -b 115200

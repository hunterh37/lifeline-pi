# esp32/ — ESP32-WROOM-32 pendant firmware (PlatformIO)

Same job as the Pi firmware: SOS hold, 15 s cancel countdown, MPU-6050 fall detection, relay alerts, heartbeat, wait-for-ack chime. It runs for days on a battery (the Pi Zero lasts hours) and boots instantly.

## IDE setup (macOS)

```bash
brew install platformio                      # pio CLI (includes esptool + toolchains)
brew install --cask visual-studio-code
code --install-extension platformio.platformio-ide
```
In VS Code: **File → Open Folder → `lifeline-pi/esp32`**. The PlatformIO toolbar at the bottom has ✓ Build, → Upload and 🔌 Monitor.

## Flash

1. `cp include/secrets.example.h include/secrets.h` and set Wi-Fi, relay URL and device ID. The ESP32 only does **2.4 GHz** Wi-Fi.
2. Plug the board in with a **data** USB cable. `ls /dev/cu.*` should show `cu.usbserial-XXXX` (CP2102/CH340) or `cu.wchusbserial…`.
3. `./flash.sh` (or `pio run -t upload && pio device monitor`).

### Troubleshooting

| Symptom | Fix |
|---|---|
| No `/dev/cu.usbserial*` | Swap cable (many are charge-only). Check the USB chip on the board: CP2102 → [Silicon Labs driver](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers), CH340/CH9102 → [WCH driver](https://www.wch-ic.com/downloads/CH34XSER_MAC_ZIP.html); approve it in System Settings → Privacy & Security. |
| `Failed to connect … Wrong boot mode` | Hold **BOOT**, tap **EN/RST**, release BOOT when "Connecting…" shows. |
| Upload stalls at 921600 | Set `upload_speed = 115200` in `platformio.ini`. |
| `IMU NOT FOUND` | Check SDA→21, SCL→22, VCC→3V3, GND. |
| Brownout reset loop | Power the buzzer/motor through the transistor, not straight from a GPIO; use a better USB port. |

## Wiring (see `include/pins.h`)

| Part | ESP32 pin |
|---|---|
| MPU-6050 SDA / SCL / VCC / GND | GPIO21 / GPIO22 / 3V3 / GND |
| SOS button (to GND) | GPIO27 |
| LED | GPIO2 (on-board) |
| Active buzzer + | GPIO25 |
| Vibration motor (via NPN) | GPIO26 |
| Battery divider (100k/100k) | GPIO34 |

## Tests

`pio test -e native` runs the fall detector unit tests on your Mac.

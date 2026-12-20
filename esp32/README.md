# esp32/ — ESP32-WROOM-32 pendant firmware (PlatformIO)

The Lifeline device firmware: SOS hold, 15 s cancel countdown, MPU-6050 fall detection, relay alerts, heartbeat, wait-for-ack chime. It runs for days on a battery and boots instantly.

With HC-SR04 sonars wired (see [`../hardware/WIRING.md`](../hardware/WIRING.md)) the same board boots as the **EchoStep shoe pod**: it streams 100 Hz accel + gyro and sonar ranges to the relay's mapper, buzzes on trip warnings, and turns fall detection off (heel strikes look like falls). The mode is picked at boot, so press **EN** after plugging sonars in.

## IDE setup (macOS)

```bash
brew install platformio                      # pio CLI (includes esptool + toolchains)
brew install --cask visual-studio-code
code --install-extension platformio.platformio-ide
```
In VS Code: **File → Open Folder → `lifeline-pi/esp32`**. The PlatformIO toolbar at the bottom has ✓ Build, → Upload and 🔌 Monitor.

## Flash

1. Optional: `cp include/secrets.example.h include/secrets.h` and set Wi-Fi, relay URL and device ID. The ESP32 only does **2.4 GHz** Wi-Fi (on an iPhone hotspot turn on *Maximize Compatibility*). Without it the board uses the USB tether: run `make bridge` on the laptop.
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

Full diagram with the BMI160 and HC-SR04s: [`hardware/ESP32-WIRING.svg`](../hardware/ESP32-WIRING.svg)
(regenerate with `python3 docs/build_wiring_svg.py`). The IMU is auto-detected at boot: **BMI160**
(0x68/0x69, read from its FIFO), LSM6DS3 family (0x6A/0x6B) or MPU-6050 (0x68), all at ±16 g / ±2000 °/s.

## Research stream

With `LIFELINE_STREAM 1` (default, in `secrets.h`) every IMU sample goes to the relay's
`/stream/{DEVICE_ID}/frames` about 5 times a second (or over USB through `server/serial_bridge.py`)
for the Research Studio (`studio/`). Each sample carries an acquisition counter and a microsecond
timestamp so the Studio can measure loss and timing. Set `STREAM_TOKEN` if the relay requires one.
The firmware has **not been compiled or run on hardware in CI**; check the boot line says `IMU BMI160`.

| Part | ESP32 pin |
|---|---|
| IMU (BMI160 / LSM6DS3 / MPU-6050) SDA / SCL / VCC / GND | GPIO21 / GPIO22 / 3V3 / GND |
| BMI160 CS / SDO | 3V3 (I2C mode) / GND (address 0x68) |
| SOS button (to GND) | GPIO27 |
| LED | GPIO2 (on-board) |
| Active buzzer + | GPIO25 |
| Vibration motor (via NPN) | GPIO26 |
| Battery divider (100k/100k) | GPIO34 |
| HC-SR04 #1 (toe) TRIG / ECHO / VCC | GPIO18 / GPIO19 via 1k-2k divider / 5V |
| HC-SR04 #2 (side, optional) TRIG / ECHO / VCC | GPIO16 / GPIO17 via 1k-2k divider / 5V |

Full wiring map with both sonars: [`../hardware/WIRING.md`](../hardware/WIRING.md).

## Tests

`pio test -e native` runs the fall detector unit tests on your Mac.

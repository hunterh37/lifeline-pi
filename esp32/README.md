# esp32/ — Lifeline ESP32 firmware (PlatformIO)

Same job as the Pi firmware: SOS hold, 15 s cancel countdown, fall detection, relay alerts, heartbeat, and a chime when someone acknowledges. It runs for days on a battery (the Pi Zero lasts hours) and boots instantly.

| Env | Board | What it does |
|---|---|---|
| `esp32dev_shoe` (default) | ESP32 DevKit V1 (WROOM-32, pins D13…D34) | Smart shoe with a BMI160: same features as below, BOOT button for SOS, blue LED for warnings. Soldered wiring: [`hardware/WIRING-ESP32-DEVKIT-SHOE.md`](../hardware/WIRING-ESP32-DEVKIT-SHOE.md) |
| `esp32s3_shoe` | ESP32-S3 | **Smart shoe:** HC-SR04 at the toe warns of obstacles, BMI160 tracks strides and watches for falls |
| `esp32s3` | ESP32-S3 | BMI160 pendant + HC-SR04 floor zone on one board |
| `esp32s3_pendant` | ESP32-S3 | Wearable only (BMI160) |
| `esp32s3_room` | ESP32-S3 | Fixed room node: HC-SR04 (+ optional wall SOS button), no IMU |
| `esp32dev` | ESP32-WROOM-32 | Original build with an MPU-6050 |

## Smart shoe (`esp32s3_shoe`)

The HC-SR04 sits at the toe looking forward; the BMI160 sits on the shoe (heel or tongue) and tracks each stride of that foot.

**How it decides when to warn:**
- **Foot flat only.** Mid-swing the toe points at the floor or the ceiling and the readings are junk. The IMU knows when the foot is flat on the ground (no rotation, 1 g), and only those readings count.
- **Walking only.** Standing next to the kitchen counter shouldn't buzz forever. Warnings fire while walking (a stride in the last 2.5 s).
- **Parking-sensor feedback** on the vibration motor (GPIO7): no obstacle within 100 cm = quiet. 100 → 40 cm = pulses that speed up. Under 40 cm = fast pulses + buzzer. The LED mirrors it: dim green walking, yellow warn, red danger.
- **Gait data for the app:** steps, smoothed stride time and the number of obstacle warnings go in every heartbeat. Stride time creeping up over weeks is an early fall-risk sign, which the hub can track against the wearer's own history.

**Mounting matters more than code.** The HC-SR04 beam is roughly ±15°. At 5 cm off the ground and pointing level, its lower edge hits the floor about 20 cm ahead, and the sensor only reports the *first* echo, so it would be blind beyond that. **Tilt it up 10–15°.** Send `c` standing still on open floor (nothing within 3 m): it reports either "beam is clear of the floor: good aim" or the distance where the floor is clipping the beam. Re-tilt until it's clear.

**What it can and can't see:**
- ✅ Walls, furniture, doors, boxes, a step up, a person.
- ❌ Low trip hazards under the beam (rug edges, cables, thresholds under ~5 cm), a step down or a stair edge, and soft things that absorb ultrasound (cushions, fluffy rugs). A second sensor pointing down-forward would catch drop-offs (a stair edge = the floor distance jumps). A VL53L1X time-of-flight sensor is better for low obstacles.

**Bench test (no walking needed):** flash, open the monitor, send `b` for bench mode (every reading trusted, warns without walking). Move your hand toward the sensor: yellow pulsing from 1 m, faster as you get closer, red plus buzzer inside 40 cm. Send `b` again for normal mode, hold the board flat and "walk" it in your hand (swing it, set it down flat, repeat). `s` shows foot flat/moving, walking/still and the step count.

**Power today vs in a real shoe:** today the HC-SR04's VCC goes to the S3's **5V pin**, which only has 5 V while USB is plugged in. On a battery (LiPo → 3.3 V), that pin is dead and the sensor won't work. For an untethered shoe, use an **HC-SR04P / RCWL-1601** (runs on 3.3 V, no ECHO divider) or a small 5 V boost converter. The standard HC-SR04 is also bulky and not splash-proof; plan an enclosure, or move to a VL53L1X.

**Fall monitor (shoe).** A pendant sees the torso go horizontal; a shoe can't, so it watches for what a fall does to a foot:

| Sees | Result |
|---|---|
| Walking, then the shoe tips over (on its side or toe up, > 50° from the flat pose it learns while you walk), a jolt > 2.5 g, then still for 4 s | **Fall** (`source: shoe`, confidence medium) |
| Same, but no jolt (slid down a wall, slumped), still for 15 s | **Possible fall** (confidence low) |
| Sat down: sole stays flat | nothing |
| Knelt down, then got up and walked on | nothing (cancelled when the shoe goes flat again) |
| Crossed legs / rested foot on its side well after walking | nothing (strides not recent) |

Either one starts the usual 15 s countdown (press BOOT to cancel), and two real strides during the countdown cancel it automatically ("walking again"). Hold BOOT for SOS as always. The monitor needs a few steps after power-on to learn what "flat" is for that shoe; `s` shows `armed` once it has.

Bench test: walk the board flat in your hand for 4–5 "strides" (swing, set it down flat, repeat), then flip it onto its edge with a firm tap on the table and leave it still. You should see `[fall] walking interrupted…`, then `FALL` after ~4 s and the countdown. Without the tap, it's `POSSIBLE FALL` after ~15 s. Pick it up and "walk" again to see it cancel.

Limits: a shoe can't tell a fall from deliberately lying down on the floor right after walking, and falls where the feet stay flat (collapsing straight down onto the knees, then sitting) can be missed. Pair it with the pendant or a room sensor for real use.

## What the HC-SR04 adds as a room sensor (`esp32s3`, `esp32s3_room`)

A single ultrasonic sensor can't map a room (narrow ~15° beam, one distance). What it does well is **watch one fixed spot**, so it works as a *floor-zone sensor*:

1. Mount it on the ceiling (or high on a wall) pointing **down** at the place where a fall is most likely: beside the bed, the bathroom floor, between armchair and door. At 2.5 m the beam covers a circle about 65 cm across.
2. On first boot it measures the empty floor. That is its "map", saved in flash. Send `c` to redo it.
3. It then reports what is under it by height above the floor: `empty` (< 15 cm), `low` (< 60 cm, someone lying), `mid` (< 140 cm, sitting or kneeling), `tall` (standing).

That gives three useful signals:

| Signal | Meaning | What the firmware does |
|---|---|---|
| **Went down** | `mid`/`tall` became `low` within 5 s | Logged. If the pendant is counting down a fall, its confidence becomes **high** |
| **On the floor too long** | Still `low` 30 s after going down | Raises a `fall` alert with `source: room_sensor`, **even if the pendant isn't worn** (in the shower, at night) |
| **Upright** | Pendant fell but someone is standing in the zone | Pendant alert still goes out, marked `confidence: low` (dropped pendant?) |

Rules it follows:
- The room sensor never *suppresses* a pendant alert, because it only sees one spot. It only grades the alert.
- Something that appears low without anyone upright first (a pet, a laundry basket) never alerts.
- A room-sensor alert cancels itself if the person stands up during the countdown, because nobody can reach a ceiling button.

Each room node is also a presence sensor (the zone goes in every heartbeat), so several nodes later give room-level "last seen in the bathroom" data for the app. For real mapping, scan the sensor on a servo, or better, use a mmWave radar (LD2410/LD2450), which sees through shower curtains and doesn't need a line of sight.

## Wiring: ESP32-S3 (`include/pins.h`), same for the shoe and the room-sensor builds

Full step-by-step guide with header pin numbers, the divider and the motor transistor circuit: [`hardware/WIRING-ESP32S3-SHOE.md`](../hardware/WIRING-ESP32S3-SHOE.md).

| Part | Pin | ESP32-S3 |
|---|---|---|
| BMI160 | VIN / 3V3 | 3V3 |
| | GND | GND |
| | SCL | GPIO9 |
| | SDA | GPIO8 |
| | SAO / SDO | leave as is (firmware tries 0x69, then 0x68) |
| HC-SR04 | VCC | **5V** (VBUS/5V pin) |
| | GND | GND |
| | TRIG | GPIO4 |
| | ECHO | **GPIO5 through a divider**: ECHO → 1 kΩ → GPIO5, and GPIO5 → 2 kΩ → GND |
| SOS / cancel button | | on-board **BOOT** button (GPIO0), so nothing to wire |
| Status LED | | on-board RGB LED (GPIO48; v1.1 boards: change to 38) |
| Buzzer / vibration motor (optional) | | GPIO6 / GPIO7 (motor through an NPN, as in `hardware/WIRING.md`) |
| Battery divider (optional) | | GPIO10 |

> **The divider is not optional.** The HC-SR04 ECHO pin outputs 5 V and ESP32-S3 pins are not 5 V tolerant. A 1k/2k divider gives about 3.3 V. Or use an **HC-SR04P / RCWL-1601**, which runs on 3.3 V and needs no divider.

If your existing hardware uses different pins, change them in `include/pins.h`.

## Setup on Windows

1. Install [VS Code](https://code.visualstudio.com/) and the **PlatformIO IDE** extension. Or use the CLI:
   ```powershell
   pip install platformio
   ```
2. **File → Open Folder → `lifeline-pi/esp32`**. The PlatformIO toolbar at the bottom has ✓ Build, → Upload and 🔌 Monitor.
3. Plug into the board's **USB** port (native USB; the default env prints there). Some S3 boards have a second port labelled **UART/COM**; to use that one, set `-DARDUINO_USB_CDC_ON_BOOT=0` in `platformio.ini`.
4. Optional, for Wi-Fi alerts: copy `include/secrets.example.h` to `include/secrets.h` and fill it in (2.4 GHz only). **Without `secrets.h` the firmware runs offline** and prints each alert it would have sent. That's the easiest way to start.

```powershell
pio run -e esp32s3_shoe -t upload
pio device monitor
```
(Use `-e esp32s3` for the pendant + room-sensor build.)

## Bench test, step by step (pendant + room-sensor build)

Open the serial monitor. Commands: `h` help, `s` status, `r` raw CSV on/off, `f` simulate a fall, `c` recalibrate the floor zone.

1. **Boot:** you should see `[imu] BMI160 ok`. If you get `NOT FOUND`, the next line lists the I2C addresses it found (none = wiring).
2. **Zone calibration:** point the HC-SR04 at a wall or the floor 1–3 m away, keep the beam clear, and wait for `[zone] floor is NNN cm away`.
3. **Zone states:** "height" means distance in front of the calibrated surface. With the sensor 2 m from a wall: hand 20–60 cm from the sensor = `tall`, about 1 m = `mid`, 15–60 cm in front of the wall = `low`. Watch `[zone] -> tall/mid/low` as you move it. To fake a fall for the sensor, hold your hand near the sensor for 2 s, then move it close to the wall and hold it there. You should see `went DOWN`, then 30 s later `still on the floor` and a countdown. Lift your hand high again during the countdown and it cancels.
4. **Alert path:** send `f`. The LED flashes red for 15 s, then the alert JSON prints (or posts, if online). Press BOOT during the countdown to cancel. Hold BOOT for 1 s for an SOS.
5. **Real fall detection:** the detector needs free fall (< 0.4 g), then an impact (> 2.5 g) within 1 s, then 2 s of stillness, **and** at least 45° of orientation change. So hold the board **upright**, drop it about 50 cm onto a pillow, and let it land **flat**. A board dropped flat onto a flat surface is ignored on purpose ("sat down hard"). A soft pillow may not reach 2.5 g; a folded towel on a table is better.
6. **Tuning data:** send `r` to stream `t_ms,ax,ay,az,gx,gy,gz,g,zone_cm` at 100 Hz. Copy it into a spreadsheet to see what your falls and non-falls look like, then adjust `FallConfig` in `lib/FallDetector/FallDetector.h` or `makeFallConfig()` in `src/main.cpp`.

To see it end to end with the app, run the relay server (`server/README.md`) on your laptop and set `RELAY_URL` to `http://<laptop-LAN-IP>:8000` in `secrets.h`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| No serial output (S3) | Wrong USB port for the `ARDUINO_USB_CDC_ON_BOOT` setting (see step 3 above). Press RST after opening the monitor. |
| No COM port appears | Swap the cable (many are charge-only). Older boards with a CP2102/CH340 chip need the Silicon Labs / WCH driver. |
| `Failed to connect … Wrong boot mode` | Hold **BOOT**, tap **RST**, release BOOT when "Connecting…" shows. |
| `IMU NOT FOUND`, scan shows nothing | Check SDA→8, SCL→9, VIN→3V3, GND. |
| Zone always `unknown`, never calibrates | No echoes: check the 5 V supply and the ECHO divider, and aim at a hard surface within 4 m. Soft fabric absorbs ultrasound. |
| Zone jumps around | Something at the edge of the beam. Aim straight down; mount it away from walls and ceiling fans. |
| Brownout reset loop | Power the buzzer/motor through the transistor, not straight from a GPIO; use a better USB port. |

## Tests

`pio test -e native` runs the fall-detector, floor-zone and shoe (gait + obstacle) unit tests on your computer (needs a C++ compiler: on Windows, install MSYS2/MinGW or run it in WSL).

## Known limits of this proof of concept

- Alerts that can't be sent are dropped, not queued.
- HTTP calls block the loop for up to 5 s, which pauses sampling while it waits for an acknowledgement.
- There is no deep sleep yet, so battery life isn't representative.
- The thresholds are starting points, not tuned on real falls.

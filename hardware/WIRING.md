# Wiring: ESP32-WROOM-32 DevKit

One board does both jobs. With no sonars plugged in it boots as the **pendant** (SOS button + fall
detection). With an HC-SR04 on sensor 1 it boots as the **EchoStep shoe pod** (sonar mapping + trip
warnings; fall detection off, SOS still works). Pin numbers are GPIO numbers, as printed on the
DevKit silkscreen (`D18` = GPIO18). Source of truth: [`esp32/include/pins.h`](../esp32/include/pins.h).

![EchoStep wiring map](wiring-echostep.svg)

**IMU: the firmware auto-detects a BMI160, LSM6DS3 or MPU-6050** on the same four wires (3V3, GND,
SDA GPIO21, SCL GPIO22). A **BMI160** breakout also needs **CS → 3V3** (keeps it in I2C mode) and
**SDO → GND** (address 0x68; SDO → 3V3 gives 0x69, also detected). Full ESP32 + BMI160 + HC-SR04
diagram: [`ESP32-WIRING.svg`](ESP32-WIRING.svg) ([PNG](ESP32-WIRING.png)).

## Sonar sensor 1 (toe, required for EchoStep)

Mount on the toe, beam pointing forward and tilted **15° down**, about 25 cm in front of the IMU.

| HC-SR04 #1 pin | Goes to | Notes |
|---|---|---|
| VCC | ESP32 **5V / VIN** | The HC-SR04 needs 5 V. With USB power the DevKit's 5V pin supplies it |
| TRIG | ESP32 **GPIO18** | 3.3 V trigger is enough, wire it straight |
| ECHO | **1 kΩ** → ESP32 **GPIO19**, with **2 kΩ** from GPIO19 to GND | ECHO is a 5 V signal: the divider brings it to 3.3 V. Never connect it straight |
| GND | ESP32 **GND** | Common ground |

## Sonar sensor 2 (side, optional)

Same pod, beam turned **45° to the left** of the toe and 15° down. Adds the side of the room to the
map. The firmware fires the two sonars alternately so they don't hear each other's pings.

| HC-SR04 #2 pin | Goes to | Notes |
|---|---|---|
| VCC | ESP32 **5V / VIN** | Shared with sensor 1 |
| TRIG | ESP32 **GPIO16** | |
| ECHO | **1 kΩ** → ESP32 **GPIO17**, with **2 kΩ** from GPIO17 to GND | Same divider as sensor 1 |
| GND | ESP32 **GND** | |

```
                         ESP32-WROOM-32 DevKit
                        ┌─────────────────────┐
   HC-SR04 #1 (toe)     │                     │     HC-SR04 #2 (side, optional)
  ┌──────────────┐      │                     │      ┌──────────────┐
  │ VCC ─────────┼──────┤ 5V/VIN ─────────────┼──────┼──────── VCC  │
  │ TRIG ────────┼──────┤ GPIO18      GPIO16 ├┼──────┼──────── TRIG │
  │ ECHO ──[1k]──┼──┬───┤ GPIO19      GPIO17 ├┼───┬──┼──[1k]── ECHO │
  │              │ [2k] │                     │  [2k] │              │
  │ GND ─────────┼──┴───┤ GND ────────────────┼───┴──┼──────── GND  │
  └──────────────┘      │                     │      └──────────────┘
                        │ 3V3 ── MPU-6050 VCC │
                        │ GPIO21 ─ MPU SDA    │
                        │ GPIO22 ─ MPU SCL    │
                        │ GND ─── MPU GND     │
                        └─────────────────────┘
       [2k] = 2 kΩ from the ESP32 echo pin to GND.  1k + 2k turns 5 V into 3.3 V.
       No 2 kΩ? Use two 1 kΩ in series, or 1.8 kΩ / 2.2 kΩ (anything giving ~3.0-3.4 V).
```

## The rest of the board (pendant parts, shared by both modes)

| Part | ESP32 pin | Notes |
|---|---|---|
| MPU-6050 VCC / GND | 3V3 / GND | |
| IMU SDA / SCL (MPU-6050 or BMI160) | GPIO21 / GPIO22 | I2C 0x68. On the shoe: flat on the heel pod, printed **X arrow toward the toe** (else remap in `pins.h`) |
| SOS button | GPIO27 → button → GND | Internal pull-up. Hold 1 s = SOS, tap = cancel the countdown |
| LED | GPIO2 | On-board blue LED on most DevKits |
| Active buzzer | GPIO25 → buzzer(+), buzzer(−) → GND | Countdown beeps, "help is coming" chime, trip-warning double buzz |
| Vibration motor | GPIO26 → 1 kΩ → 2N2222 base; emitter → GND; collector → motor(−); motor(+) → 3V3; 1N4148 across the motor | Never drive the motor straight from a pin |
| Battery sense (optional) | LiPo+ → 100 kΩ → GPIO34 → 100 kΩ → GND | Reports battery % in heartbeats |

## Power

- **Demo:** USB power bank (or the laptop) into the DevKit's USB port. Powers the board, the 5 V
  sonars and the IMU, and the USB cable can carry the data too (see *USB tether* below).
- **Battery build:** 1S LiPo → TP4056 charger → MT3608 boost set to 5.0 V → DevKit 5V/VIN.

## Bring-up checklist

1. Flash: `cd esp32 && ./flash.sh` (copy `include/secrets.example.h` to `include/secrets.h` first for Wi-Fi).
2. The boot banner shows what was found:
   `EchoStep ESP32 esp32-pendant-001 | IMU ok | sonar #1 ok #2 - | EchoStep shoe mode | relay ...`
   - `IMU NOT FOUND`: check SDA 21 / SCL 22 / 3V3.
   - `sonar #1 -`: check 5 V on VCC, TRIG on 18, and the ECHO divider into 19.
3. Relay: `make server`. Then either Wi-Fi (in `secrets.h`) or the **USB tether**:
   `make bridge`. It forwards sonar frames, alerts and heartbeats, and buzzes the shoe on trip warnings.
4. iPhone app, **Map** tab: walk a lap around a table and the point cloud fills in. Start each walk
   from the same spot facing the same way: the map is anchored to where you start walking.

## Tuning fall detection (pendant mode)

Defaults in [`esp32/lib/FallDetector/FallDetector.h`](../esp32/lib/FallDetector/FallDetector.h):
free-fall < 0.4 g, impact > 2.5 g within 1 s, then 2 s of stillness (±0.25 g around 1 g).

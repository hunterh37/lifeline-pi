# Wiring: ESP32-S3 smart shoe (`esp32s3_shoe`)

The ESP32-S3 powers and reads everything over USB today: BMI160 motion sensor, HC-SR04 distance sensor, buzzer and vibration motor. Pin numbers match `esp32/include/pins.h`.

## Parts

| Qty | Part | Notes |
|---|---|---|
| 1 | ESP32-S3-DevKitC-1 (or a clone) | USB-C powered today |
| 1 | BMI160 breakout (GY-BMI160) | 3.3 V I2C |
| 1 | HC-SR04 ultrasonic sensor | Needs 5 V. HC-SR04P / RCWL-1601 run on 3.3 V |
| 1 | 1 kΩ resistor | ECHO divider, top |
| 1 | 2 kΩ resistor (or two 1 kΩ in series) | ECHO divider, bottom |
| 1 | Active buzzer, 3–5 V | Optional |
| 1 | Coin vibration motor, 3 V | Optional |
| 1 | 2N2222 / PN2222A NPN transistor | Motor driver |
| 1 | 1 kΩ resistor | Transistor base |
| 1 | 10 kΩ resistor | Optional: keeps the motor off while the board boots |
| 1 | 1N4148 diode | Flyback protection across the motor |
| — | Breadboard + jumper wires | |

## Where the pins are

On the DevKitC-1, **every pin this build uses is on the left header (J1)** when the USB ports face down. Clones sometimes shuffle pins, so check the silkscreen printed next to each pin.

| J1 pin | Label | Goes to |
|---|---|---|
| 1 | 3V3 | BMI160 3V3 (or VIN), BMI160 CS, motor + |
| 2 | 3V3 | (spare 3V3) |
| 3 | RST | — |
| 4 | **GPIO4** | HC-SR04 TRIG |
| 5 | **GPIO5** | ECHO divider middle point |
| 6 | **GPIO6** | Buzzer + |
| 7 | **GPIO7** | 1 kΩ → transistor base |
| 8 | GPIO15 | — |
| 9 | GPIO16 | — |
| 10 | GPIO17 | — |
| 11 | GPIO18 | — |
| 12 | **GPIO8** | BMI160 SDA |
| 13 | GPIO3 | — (strapping pin, leave free) |
| 14 | GPIO46 | — (strapping pin, leave free) |
| 15 | **GPIO9** | BMI160 SCL |
| 16 | GPIO10 | (battery divider later, optional) |
| 17–20 | GPIO11–14 | — |
| 21 | **5V** | HC-SR04 VCC |
| 22 | **GND** | Ground rail (everything's GND) |

Use these as already-wired, so nothing to connect: **BOOT** button (GPIO0) = SOS hold / cancel, **RGB LED** (GPIO48; GPIO38 on v1.1 boards) = status.

## Connection list

Run **one ground rail** on the breadboard from J1 pin 22, and connect every GND below to it.

### BMI160 (I2C)

| BMI160 pin | Connect to | Wire colour (suggested) |
|---|---|---|
| 3V3 (or VIN if there is no 3V3 pin) | ESP32 3V3 | orange |
| GND | GND rail | black |
| SCL | GPIO9 | green |
| SDA | GPIO8 | blue |
| CS | ESP32 3V3 | orange: holding CS high keeps the chip in I2C mode |
| SAO / SDO | leave as is, or GND | Sets the address: GND = 0x68, 3V3 = 0x69. The firmware tries both |
| INT1 / INT2 | not connected | |

Most GY-BMI160 boards already have the SDA/SCL pull-up resistors fitted. On the shoe, mount the BMI160 firmly (heel or tongue) so it moves with the foot; the firmware learns which way is "flat".

### HC-SR04

| HC-SR04 pin | Connect to | Wire colour |
|---|---|---|
| VCC | ESP32 **5V** (J1 pin 21) | red |
| TRIG | GPIO4 (direct: a 3.3 V pulse is enough) | purple |
| ECHO | **1 kΩ** → middle point → GPIO5; middle point → **2 kΩ** → GND | pink |
| GND | GND rail | black |

```
HC-SR04 ECHO ──[ 1kΩ ]──┬──── GPIO5
                        │
                     [ 2kΩ ]
                        │
                       GND
```
ECHO swings 0–5 V. The divider makes that 5 V × 2k / (1k + 2k) = **3.3 V**, which is safe for the ESP32-S3. **Without it, the 5 V on GPIO5 can damage the board.** Other ratios that work: 2.2 kΩ / 3.3 kΩ (3.0 V), 10 kΩ / 20 kΩ. With an HC-SR04P on 3.3 V you need no divider.

**Mounting:** at the toe, pointing forward and **tilted up 10–15°**, so the beam (about ±15°) doesn't hit the floor. Send `c` on open floor to check the aim.

### Buzzer (optional)

| Buzzer pin | Connect to |
|---|---|
| + (long leg / red) | GPIO6 |
| − | GND rail |

Use an **active** buzzer, which beeps by itself when given voltage. A passive one only clicks. An S3 pin should supply 20 mA at most: if your buzzer draws more (check its datasheet), drive it through a transistor the same way as the motor.

### Vibration motor (optional, through a transistor)

A motor draws 60–100 mA, far more than a GPIO pin can give, so the pin switches an NPN transistor and the transistor switches the motor.

```
3V3 ─────────┬───────────┐
             │           │
         motor (+)   1N4148 cathode (stripe)
             │           │
         motor (−)   1N4148 anode
             │           │
             └─────┬─────┘
                   │
                   C
GPIO7 ──[ 1kΩ ]── B   2N2222
           │       E
        [10kΩ]     │
           │      GND
          GND
```

| From | To |
|---|---|
| GPIO7 | 1 kΩ resistor → transistor **base (B)** |
| Transistor base | 10 kΩ → GND (optional: keeps it off during boot) |
| Transistor **emitter (E)** | GND rail |
| Transistor **collector (C)** | motor − (blue/black lead) |
| Motor + (red lead) | ESP32 3V3 |
| 1N4148 diode | across the motor: **stripe (cathode) on the 3V3 / motor + side**, other end on the collector |

**2N2222 pinout:** for the plastic PN2222A / 2N2222A (TO-92), hold it with the flat face toward you and legs down: **E – B – C** from left to right. Metal-can 2N2222 parts are different, so check your part's datasheet. The diode soaks up the voltage spike when the motor switches off. Fitted backwards, it shorts 3V3 whenever the motor runs.

## Before you plug in USB

1. Use a multimeter (continuity mode) to check that 5V and 3V3 are not touching GND.
2. HC-SR04 VCC is on **5V**, the BMI160 is on **3V3**, never the other way round.
3. The ECHO divider is in place, and GPIO5 connects to the *middle* point.
4. Diode stripe faces 3V3.
5. Flash: `pio run -e esp32s3_shoe -t upload`, then `pio device monitor`. You should see `[imu] BMI160 ok`. Send `b` (bench mode) and move your hand in front of the sensor: the LED goes yellow then red, and the motor pulses.

## Moving it into a real shoe

The 5V pin only has power while USB is connected. On a LiPo battery, use an HC-SR04P (3.3 V) or add a small 5 V boost converter, put the battery and board in the heel or on the back of the shoe, and run short shielded wires to the sensor at the toe.

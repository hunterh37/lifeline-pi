# Wiring: EchoStep shoe pod on the ESP32 DevKit V1, soldered

This is for the 30-pin **ESP32 DevKit V1** (ESP-WROOM-32 under the metal cover). Its pins are printed **D13 … D34** on one side and **D15 … D23** on the other. No breadboard is needed: wires are soldered straight to the pins. It runs the standard firmware in [`esp32/`](../esp32) (env `esp32dev`). Pin numbers come from [`esp32/include/pins.h`](../esp32/include/pins.h) and match [`WIRING.md`](WIRING.md).

## How the firmware behaves

The firmware picks its mode at boot:

- **EchoStep shoe mode:** at least one HC-SR04 answered at boot.
  - The pod streams 100 Hz accelerometer and gyro readings, plus the sonar distances, to the relay server.
  - The relay's mapper decides when there is a trip hazard and sends a **trip warning** back. The pod then gives **two short buzzes** on the buzzer and the motor.
  - **Fall detection is off** in this mode, because heel strikes look like falls. The SOS button still works.
- **Pendant mode:** no HC-SR04 answered. It does fall detection and SOS.

Press **EN** after connecting or disconnecting a sonar, because the mode is only chosen at boot.

**Trip warnings need the relay running**, reached over Wi-Fi or through the USB bridge (see the end of this guide). The pod does not make obstacle decisions on its own.

## The board's pins (USB at the bottom)

| Left side (top → bottom) | Right side (top → bottom) |
|---|---|
| EN: reset button side | D23 |
| VP (36) | **D22**: BMI160 SCL |
| VN (39) | TX0 |
| D34 | RX0 |
| D35 | **D21**: BMI160 SDA |
| D32 | **D19**: HC-SR04 #1 ECHO (through the divider) |
| D33 | **D18**: HC-SR04 #1 TRIG |
| **D25**: buzzer + (optional) | D5 |
| **D26**: motor transistor (optional) | **TX2 (D17)**: HC-SR04 #2 ECHO (optional, through a divider) |
| **D27**: SOS button | **RX2 (D16)**: HC-SR04 #2 TRIG (optional) |
| D14 | D4 |
| D12 | D2: on-board blue LED |
| D13 | D15 |
| **GND**: HC-SR04 GND, button | **GND**: BMI160 GND |
| **VIN**: HC-SR04 VCC (5 V from USB) | **3V3**: BMI160 VIN |

The blue **LED** on D2 flashes during the 15 s alert countdown. The on-board **BOOT** button is only for flashing: the firmware uses D27 for SOS.

## Connections

### BMI160 → right side (4 wires + 2 links)

| BMI160 pin | Solder to |
|---|---|
| VIN (or 3V3) | **3V3** |
| GND | **GND** (right side, next to 3V3) |
| SDA | **D21** |
| SCL | **D22** |
| CS | a short wire to the BMI160's own VIN/3V3 pad: keeps it in I2C mode |
| SDO (SAO) | a short wire to the BMI160's own GND pad: address 0x68 (to 3V3 gives 0x69, also detected) |
| INT1, INT2 | nothing |

The firmware also detects an LSM6DS3 or MPU-6050 on the same four wires.

### HC-SR04 #1, toe → both sides (4 wires + 2 resistors)

| HC-SR04 pin | Solder to |
|---|---|
| VCC | **VIN** (left side, bottom). 5 V while USB is plugged in |
| GND | **GND** (left side, next to VIN) |
| TRIG | **D18** |
| ECHO | **1 kΩ → D19**, and a **2 kΩ** from the D19 side of the 1 kΩ to GND |

**The ECHO divider, soldered in line.** ECHO is a 5 V signal and the ESP32's pins take 3.3 V at most, so never connect it straight to D19.

```
HC-SR04 ECHO ──[ 1 kΩ ]──●───────────── wire to D19
                          │
                       [ 2 kΩ ]
                          │
HC-SR04 GND ─────────────●───────────── wire to GND (left side)
```

1. Twist one leg of the 1 kΩ and one leg of the 2 kΩ together with the stripped end of the D19 wire. Solder, then cover with heat-shrink. That joint is the "●" next to D19.
2. Solder the other leg of the 1 kΩ to the ECHO wire coming from the sensor.
3. Solder the other leg of the 2 kΩ onto the HC-SR04's GND wire (strip a little insulation mid-wire, or join it at the sensor's GND pin).
4. Heat-shrink every joint so no bare leg can touch another.

No 2 kΩ? Two 1 kΩ in series work, or 1.8 kΩ / 2.2 kΩ (anything giving about 3.0–3.4 V).

### HC-SR04 #2, side (optional)

It adds the side of the room to the map. The firmware fires the two sonars in turn, so they don't hear each other's pings.

| HC-SR04 #2 pin | Solder to |
|---|---|
| VCC | splice onto sensor #1's VCC wire (VIN) |
| GND | splice onto sensor #1's GND wire |
| TRIG | **RX2 (D16)** |
| ECHO | **1 kΩ → TX2 (D17)**, with **2 kΩ** to GND: the same divider as sensor #1 |

### SOS button (2 wires)

Any push button (momentary, normally open) between **D27** and **GND**. No resistor is needed, because the firmware turns on the pin's internal pull-up.

- **Hold 1 s:** SOS alert. It starts the 15 s countdown, then sends to family.
- **Tap during a countdown:** cancels it.

Without a button the pod still works, but the wearer has no way to call for help or cancel.

### Optional: buzzer and vibration motor

The firmware uses them for:

- **Trip warning from the relay (shoe mode):** two short buzzes on both, so the wearer feels it in the shoe.
- **Alert countdown:** buzzer, motor and LED pulse for 15 s, until sent or cancelled.
- **Boot, and when family acknowledge an alert:** three short beeps on the buzzer.

The pins (D25 and D26) are already set in the firmware. You only need to wire them.

#### Buzzer (2 wires)

| Buzzer | Solder to |
|---|---|
| + (longer leg, or red wire) | **D25** |
| − | GND |

It must be an **active** buzzer: one that beeps when you just apply power. It usually has a sealed underside and a "+" on top. A passive buzzer (open underside, green circuit board showing) only clicks.

#### Vibration motor (through a transistor)

The motor draws about 60–90 mA and a pin can safely give only about 20 mA, so a transistor does the switching. Never connect the motor straight to D26.

```
                     3V3
                      │
              ┌───────●───────┐
              │               │
          motor +        1N4148 stripe (cathode) here
          [MOTOR]           [▲]
          motor −             │
              │               │
              └───────●───────┘
                      │
                      C
D26 ──[1 kΩ]──●────── B   2N2222
              │       E
          [10 kΩ]     │
         (optional)   │
              │       │
GND ──────────●───────┘
```

1. **D26** goes to a **1 kΩ** resistor, then to the transistor's **middle leg (B)**.
2. **Right leg (C)** goes to the motor's **−** (black or blue wire).
3. **Left leg (E)** goes to **GND**.
4. Motor **+** (red wire) goes to **3V3**.
5. **1N4148 diode** across the two motor wires, **stripe on the 3V3 side**. It absorbs the voltage spike when the motor switches off, which could otherwise damage the transistor. Fitted backwards, it shorts 3V3 as soon as the motor runs.
6. **10 kΩ** from B to GND is optional. It keeps the motor from twitching while the board boots.

**Transistor legs:** with the flat face toward you and the legs pointing down, the order is **E, B, C** left to right. That holds for 2N2222A / PN2222A. Others, such as the BC547, have a different order, so check its datasheet.

**Motor choice:** a 3 V coin motor (flat disc) or a small 3 V motor with an off-centre weight. Anything bigger needs its own supply.

#### Soldering these without a breadboard

- **Build it in the wires:** solder the resistor, transistor and diode straight onto the wires, like the ECHO divider. Heat-shrink every leg so none can touch.
- **Share 3V3:** the board has one 3V3 pin and the BMI160 already uses it. Splice the motor's + wire onto the BMI160's 3V3 wire (twist, solder, heat-shrink).
- **Share GND:** join the buzzer −, transistor E, button and the optional 10 kΩ into one ground wire, and solder that to a GND pin or splice it onto an existing ground wire. Don't stack several wires on one pin.

## Mounting on the shoe

The relay's mapper relies on these positions:

- **BMI160 on the heel**, lying flat, with its printed **X arrow pointing at the toe**. If it has to sit another way, change `IMU_X` / `IMU_Y` / `IMU_Z` at the bottom of `esp32/include/pins.h` (for example, arrow toward the heel: `IMU_X(-x)` and `IMU_Y(-y)`).
- **HC-SR04 #1 on the toe**, beam pointing forward and tilted **15° down**, about **25 cm in front of the IMU**.
- **HC-SR04 #2 (optional)** on the same pod, turned **45° to the left** and 15° down.

## Tips

- Solder wires to the **short top part of the header pin**, or to the pin where it leaves the board's underside, not to the long legs: they bend and snap. Female Dupont leads pushed onto the pins also work if you'd rather not solder to the board itself.
- Keep the sensor leads around 30–50 cm for the bench. In the shoe, run them along the side of the shoe with tape or a sleeve.
- Use a different wire colour per signal (red 5V, orange 3V3, black GND, blue SDA, green SCL, purple TRIG, pink ECHO) so you can check your work later.

## Before you plug in USB

1. Continuity check: VIN and 3V3 must **not** beep to GND.
2. HC-SR04 VCC is on **VIN**, the BMI160 is on **3V3**.
3. D19 (and D17 if you fitted sensor #2) goes to the joint between the two resistors, **not** straight to ECHO.
4. Install the USB driver if Windows shows no COM port: CP2102 ([Silicon Labs](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers)) or CH340 ([WCH](https://www.wch-ic.com/downloads/CH341SER_EXE.html)), whichever chip is next to the USB socket.

## Flash and check

From the `esp32` folder:

```powershell
pio run -e esp32dev -t upload
```

```powershell
pio device monitor
```

If upload sits at "Connecting…", hold **BOOT**, tap **EN**, and let go of BOOT when it starts. If it stalls partway, set `upload_speed = 115200` in `platformio.ini`.

The boot line should look like this:

```
Lifeline ESP32 esp32-pendant-001 | IMU BMI160 | sonar #1 ok #2 - | EchoStep shoe mode | relay ...
```

| If it says | Check |
|---|---|
| `IMU NOT FOUND` | BMI160 SDA → D21, SCL → D22, VIN → 3V3, GND, and CS linked to 3V3 |
| `sonar #1 -` and `pendant mode` | HC-SR04 VCC on VIN (5 V), TRIG on D18, the ECHO divider into D19; then press **EN** |

## Getting trip warnings: run the relay

The pod needs the relay server to get trip warnings, and to send alerts. Either:

- **Wi-Fi:** copy `esp32/include/secrets.example.h` to `secrets.h` and set the Wi-Fi name, password and `RELAY_URL`, then flash again. The ESP32 only does **2.4 GHz** Wi-Fi.
- **USB bridge (no Wi-Fi):** run the relay and the bridge on the laptop the shoe is plugged into. First close `pio device monitor`, because the bridge needs the COM port. From the repo folder, set up once:

  ```powershell
  cd server; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
  ```

  Start the relay (leave it running):

  ```powershell
  cd server; .venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
  ```

  In a second terminal, start the bridge, with your board's COM port:

  ```powershell
  server\.venv\Scripts\python server\serial_bridge.py --port COM5
  ```

When the relay sees a trip hazard, the serial log shows `[echostep] <label>` and the pod buzzes twice.

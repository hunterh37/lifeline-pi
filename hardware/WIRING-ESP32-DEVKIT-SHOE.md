# Wiring: smart shoe on the ESP32 DevKit V1, soldered (`esp32dev_shoe`)

This is for the 30-pin **ESP32 DevKit V1** (ESP-WROOM-32 under the metal cover). Its pins are printed **D13 … D34** on one side and **D15 … D23** on the other. No breadboard is needed: wires are soldered straight to the pins. Pin numbers match `esp32/include/pins.h` and the sonar pins in [`WIRING.md`](WIRING.md).

## The board's pins (USB at the bottom)

| Left side (top → bottom) | Right side (top → bottom) |
|---|---|
| EN | D23 |
| VP (36) | **D22**: BMI160 SCL |
| VN (39) | TX0 |
| D34 | RX0 |
| D35 | **D21**: BMI160 SDA |
| D32 | **D19**: HC-SR04 ECHO (through the divider) |
| D33 | **D18**: HC-SR04 TRIG |
| D25: buzzer + (optional) | D5 |
| D26: motor transistor (optional) | TX2 |
| D27 | RX2 |
| D14 | D4 |
| D12 | D2: on-board blue LED |
| D13 | D15 |
| **GND**: HC-SR04 GND | **GND**: BMI160 GND |
| **VIN**: HC-SR04 VCC (5 V from USB) | **3V3**: BMI160 VIN |

Already on the board, nothing to wire: the **BOOT** button (hold 1 s = SOS, tap = cancel a countdown) and the blue **LED** on D2 (pulses for obstacles, flashes during an alert countdown).

## Connections

### BMI160 → right side (4 wires)

| BMI160 pin | Solder to |
|---|---|
| VIN (or 3V3) | **3V3** |
| GND | **GND** (right side, next to 3V3) |
| SDA | **D21** |
| SCL | **D22** |
| CS | a short wire to the BMI160's own VIN/3V3 pad: keeps it in I2C mode |
| SAO, INT1, INT2 | nothing |

### HC-SR04 → both sides (4 wires + 2 resistors)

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

No 2 kΩ? Two 1 kΩ in series work, or 2.2 kΩ (gives 3.4 V). The result must stay at or below 3.3–3.4 V.

### Optional: buzzer and vibration motor

Both repeat what the blue LED shows, so the shoe works without them:

- **Motor:** buzzes in the shoe, faster as an obstacle gets closer, so the wearer feels it without looking.
- **Buzzer:** beeps for close (danger) obstacles, during the 15 s alert countdown, and when family acknowledge an alert.

The firmware already uses D25 and D26. You only need to wire them.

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
- **Share GND:** join the buzzer −, transistor E and the optional 10 kΩ into one ground wire, and solder that to a GND pin or splice it onto an existing ground wire. Don't stack several wires on one pin.

## Tips

- Solder wires to the **short top part of the header pin**, or to the pin where it leaves the board's underside, not to the long legs: they bend and snap. Female Dupont leads pushed onto the pins also work if you'd rather not solder to the board itself.
- Keep the sensor leads around 30–50 cm for the bench. In the shoe, run them along the side of the shoe with tape or a sleeve.
- Use a different wire colour per signal (red 5V, orange 3V3, black GND, blue SDA, green SCL, purple TRIG, pink ECHO) so you can check your work later.

## Before you plug in USB

1. Continuity check: VIN and 3V3 must **not** beep to GND.
2. HC-SR04 VCC is on **VIN**, the BMI160 is on **3V3**.
3. D19 goes to the joint between the two resistors, **not** straight to ECHO.
4. Install the USB driver if Windows shows no COM port: CP2102 ([Silicon Labs](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers)) or CH340 ([WCH](https://www.wch-ic.com/downloads/CH341SER_EXE.html)), whichever chip is next to the USB socket.
5. Flash and watch:
   ```powershell
   pio run -e esp32dev_shoe -t upload
   pio device monitor
   ```
   Expect `[imu] BMI160 ok`. Send `b` for bench mode and move your hand toward the sensor: the blue LED pulses faster as you get closer. If upload says "Connecting…" forever, hold **BOOT** until it starts.

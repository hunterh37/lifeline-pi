# Hardware Bill of Materials

Prices are rough USD retail (Adafruit / SparkFun / Amazon / PiShop) and will vary. Machine-readable copy: [`BOM.csv`](BOM.csv).

**Minimum pendant build: ~$92** · **Everything incl. optional + tools: ~$212**

| Category | Item | Qty | ~USD | Purpose | Notes |
|---|---|---|---|---|---|
| Core | Raspberry Pi Zero 2 W (with pre-soldered headers) | 1 | 18 | Pendant brain: Wi-Fi + BLE | Get the WH (headers) version to skip soldering |
| Core | microSD card 32 GB (A1/A2) | 1 | 8 | Raspberry Pi OS Lite | Flash with Raspberry Pi Imager; preset Wi-Fi + SSH |
| Sensing | MPU-6050 6-axis IMU breakout (GY-521) | 1 | 4 | Fall detection (accelerometer + gyro) | I2C address 0x68; MPU-9250 or LSM6DS3 also work |
| Input | 12 mm momentary push button (large/arcade style) | 1 | 2 | SOS button (hold 1 s) / cancel (tap) | Big and tactile for older users |
| Output | Active 3.3-5 V piezo buzzer | 1 | 1 | Countdown beeps + "help is coming" chime | Active buzzer = no PWM needed |
| Output | Coin vibration motor (3 V) + 2N2222 transistor + 1N4148 diode | 1 | 3 | Haptic feedback for hearing-impaired wearers | Never drive the motor straight from a GPIO |
| Output | 5 mm red LED + 330 ohm resistor | 1 | 0.5 | Status / countdown flash |  |
| Power | 3.7 V 1200 mAh LiPo battery (JST-PH) | 1 | 9 | Portable power (~5-6 h on Zero 2 W) | Bigger cell = longer demo |
| Power | Adafruit PowerBoost 1000C (or MT3608 boost + TP4056 charger) | 1 | 20 | LiPo charge + 5 V boost | 1000C has low-battery pin for alerts |
| Power | Micro-USB 5 V 2.5 A power supply | 1 | 8 | Charging + bench power |  |
| Power | MAX17048 LiPo fuel gauge (optional) | 1 | 6 | Reports battery % to app | I2C 0x36; shares the bus with the IMU |
| Location | GPS module u-blox NEO-6M (optional) | 1 | 12 | Lat/lon in alerts | UART on GPIO14/15; or use phone location instead |
| Audio | USB mini microphone (optional) | 1 | 7 | Voice "help" keyword (stretch goal) | Vosk offline speech on Pi 4/5 |
| Prototyping | Half-size breadboard | 1 | 4 | Bench prototype |  |
| Prototyping | Dupont jumper wires (F-F/M-F assorted) | 1 | 6 | Wiring |  |
| Prototyping | Perma-proto board or protoboard | 1 | 4 | Compact pendant build |  |
| Enclosure | 3D-printed pendant case (or small project box) + lanyard | 1 | 5 | Wearable housing | STL TBD in hardware/enclosure/ |
| Tools | Soldering iron kit + heat-shrink | 1 | 25 | Assembly | Skip if borrowing from hackathon hardware desk |
| Optional hub | Raspberry Pi 4/5 (2 GB+) + case + PSU | 1 | 60 | Home hub variant: mic + speaker + always-on | Same firmware; plug-in power |
| Optional hub | USB speaker or 3.5 mm speaker | 1 | 10 | Loud two-way voice prompts |  |

## Buy-first shortlist (hackathon minimum)

1. Raspberry Pi Zero 2 WH + 32 GB microSD
2. MPU-6050 (GY-521) breakout
3. Big push button, active buzzer, red LED + 330 Ω
4. LiPo + PowerBoost 1000C (or just a USB power bank for the demo)
5. Breadboard + jumper wires

Everything else is a stretch goal. See [`WIRING.md`](WIRING.md) for pinout.

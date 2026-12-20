# Hardware Bill of Materials

Prices are rough USD retail (Amazon / AliExpress / Adafruit) and will vary. Machine-readable copy: [`BOM.csv`](BOM.csv).

One **ESP32-WROOM-32** board runs everything: the pendant (SOS + fall detection) and, with HC-SR04s
plugged in, the **EchoStep** shoe pod (sonar mapping + trip warnings). Wiring: [`WIRING.md`](WIRING.md).

**Minimum EchoStep shoe build: ~$40** · **Everything incl. battery, enclosure + tools: ~$100**

| Category | Item | Qty | ~USD | Purpose | Notes |
|---|---|---|---|---|---|
| Core | ESP32-WROOM-32 DevKit (DevKitC / ESP32 DEVKIT V1) | 1 | 8 | Brain: Wi-Fi + BLE + USB serial | Boots instantly; days of battery |
| Core | USB **data** cable matching the DevKit | 1 | 4 | Flashing + USB tether to the relay | Many cables are charge-only |
| Sensing | MPU-6050 6-axis IMU breakout (GY-521) | 1 | 4 | Fall detection + step tracking (accel + gyro) | I2C 0x68 on GPIO21/22; X arrow toward the toe |
| Sensing | HC-SR04 ultrasonic sensor | 2 | 3 | Sonar #1 toe (required), #2 side 45° (optional) | 5 V part: power from 5V/VIN |
| Sensing | 1 kΩ + 2 kΩ resistors (one pair per sonar) | 2 | 0.5 | ECHO divider 5 V → 3.3 V | Never wire ECHO straight to the ESP32 |
| Input | 12 mm momentary push button | 1 | 2 | SOS (hold 1 s) / cancel (tap) | GPIO27 to GND |
| Output | Active 3.3–5 V piezo buzzer | 1 | 1 | Countdown, chime, trip-warning double buzz | GPIO25 |
| Output | Coin vibration motor + 2N2222 + 1N4148 + 1 kΩ | 1 | 3 | Haptics / trip warning in the shoe | GPIO26 via transistor |
| Power | USB power bank (any 5 V) | 1 | 12 | Demo power for board + sonars | Simplest for the hackathon |
| Power | 1200 mAh LiPo + TP4056 + MT3608 boost (5 V) | 1 | 12 | Battery build | Boost to 5.0 V so the HC-SR04s get 5 V |
| Power | 100 kΩ ×2 (optional) | 1 | 0.2 | Battery % on GPIO34 | |
| Prototyping | Half-size breadboard + Dupont jumpers | 1 | 10 | Bench prototype | |
| Enclosure | Velcro straps + toe pod + heel pod boxes | 1 | 8 | Clip-on shoe pod | Toe: sonars. Heel: ESP32 + IMU + battery |
| Enclosure | 3D-printed pendant case + lanyard | 1 | 5 | Pendant mode housing | |
| Tools | Soldering iron kit + heat-shrink | 1 | 25 | Assembly | Skip if borrowing |

## Buy-first shortlist (hackathon minimum)

1. ESP32-WROOM-32 DevKit + a USB data cable
2. MPU-6050 (GY-521) breakout
3. 2× HC-SR04 + 1 kΩ / 2 kΩ resistors
4. Big push button + active buzzer
5. Breadboard, jumpers, a USB power bank, velcro

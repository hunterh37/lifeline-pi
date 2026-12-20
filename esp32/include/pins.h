// ESP32-WROOM-32 DevKit pin map. Avoid strapping pins 0, 12, 15 and input-only 34-39 for outputs.
#pragma once
#define PIN_I2C_SDA   21   // MPU-6050 SDA
#define PIN_I2C_SCL   22   // MPU-6050 SCL
#define PIN_BUTTON    27   // SOS button to GND (internal pull-up)
#define PIN_LED        2   // on-board blue LED on most DevKits
#define PIN_BUZZER    25   // active buzzer +
#define PIN_VIBE      26   // 1k -> NPN base, motor on collector
#define PIN_BATT_ADC  34   // LiPo via 100k/100k divider (optional)

// ── EchoStep shoe pod (optional): HC-SR04 sonars ────────────────────────
// HC-SR04 runs on 5 V (VIN/5V pin). Its ECHO output is 5 V: use a 1k (series) / 2k (to GND)
// divider into the ESP32 pin. TRIG can be driven straight from 3.3 V.
#define PIN_SONAR1_TRIG 18   // #1 toe, beam forward and 15 deg down
#define PIN_SONAR1_ECHO 19
#define PIN_SONAR2_TRIG 16   // #2 (optional) side, 45 deg to the left, 15 deg down
#define PIN_SONAR2_ECHO 17

// IMU mounting on the heel pod. The mapper wants body axes x = toward the toe, y = left, z = up.
// With the MPU-6050 breakout flat and its printed X arrow pointing at the toe, keep these as is.
// Otherwise remap/flip here, e.g. arrow pointing at the heel: IMU_X(-x) and IMU_Y(-y).
#define IMU_X(x, y, z) (x)
#define IMU_Y(x, y, z) (y)
#define IMU_Z(x, y, z) (z)

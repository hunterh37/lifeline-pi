// ESP32-WROOM-32 DevKit pin map. Avoid strapping pins 0, 12, 15 and input-only 34-39 for outputs.
#pragma once
#define PIN_I2C_SDA   21   // MPU-6050 SDA
#define PIN_I2C_SCL   22   // MPU-6050 SCL
#define PIN_BUTTON    27   // SOS button to GND (internal pull-up)
#define PIN_LED        2   // on-board blue LED on most DevKits
#define PIN_BUZZER    25   // active buzzer +
#define PIN_VIBE      26   // 1k -> NPN base, motor on collector
#define PIN_BATT_ADC  34   // LiPo via 100k/100k divider (optional)

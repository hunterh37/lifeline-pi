// Pin maps. Pick the board with -DBOARD_ESP32S3 (set by the esp32s3 envs in platformio.ini).
#pragma once
#include <Arduino.h>

#if defined(BOARD_ESP32S3)
// ESP32-S3-DevKitC-1 and most S3 dev boards.
// Avoid: 0/3/45/46 as outputs (strapping), 19/20 (USB), 26-32 (flash), 33-37 (octal PSRAM on N8R8/N16R8).
#define PIN_I2C_SDA      8   // BMI160 SDA
#define PIN_I2C_SCL      9   // BMI160 SCL
#define PIN_BUTTON       0   // on-board BOOT button, so no wiring is needed. External button: use e.g. 1 (to GND)
#define PIN_BUZZER       6   // active buzzer +
#define PIN_VIBE         7   // 1k -> NPN base, motor on collector
#define PIN_BATT_ADC    10   // ADC1. LiPo via 100k/100k divider (optional)
#define PIN_SONAR_TRIG   4   // HC-SR04 TRIG (3.3 V drive is fine)
#define PIN_SONAR_ECHO   5   // HC-SR04 ECHO through a 1k/2k divider: ECHO is 5 V, S3 pins are NOT 5 V tolerant
#define LED_IS_RGB       1   // on-board WS2812
#ifdef RGB_BUILTIN
#define PIN_LED RGB_BUILTIN
#else
#define PIN_LED         48   // DevKitC-1 v1.0. v1.1 boards use 38
#endif

#else
// ESP32-WROOM-32 DevKit (DOIT "ESP32 DEVKIT V1": pins printed D2, D13 ... D34).
// Avoid strapping pins 0, 12, 15 and input-only 34-39 for outputs.
#define PIN_I2C_SDA     21   // IMU SDA (D21)
#define PIN_I2C_SCL     22   // IMU SCL (D22)
#ifndef PIN_BUTTON
#define PIN_BUTTON      27   // SOS button to GND (internal pull-up). esp32dev_shoe uses 0 = on-board BOOT button
#endif
#define PIN_LED          2   // on-board blue LED on most DevKits
#define LED_IS_RGB       0
#define PIN_BUZZER      25   // active buzzer +
#define PIN_VIBE        26   // 1k -> NPN base, motor on collector
#define PIN_BATT_ADC    34   // LiPo via 100k/100k divider (optional)
#define PIN_SONAR_TRIG  18   // HC-SR04 #1 (toe), as in hardware/WIRING.md
#define PIN_SONAR_ECHO  19   // through a 1k/2k divider (ECHO is 5 V)
#endif

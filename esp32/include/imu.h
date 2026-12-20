// IMU driver: BMI160 (default) or MPU-6050, raw registers, no library needed.
#pragma once
#include <Arduino.h>

struct ImuSample {
  float ax, ay, az;   // g
  float gx, gy, gz;   // deg/s
};

bool imuBegin();                 // true if the chip answered and is in normal mode
bool imuRead(ImuSample& s);
const char* imuName();
uint8_t imuAddress();            // 0 if not found
void imuScan(Print& out);        // list every I2C address that answers (wiring help)

#include "imu.h"

#include <Wire.h>

#include "features.h"
#include "pins.h"

static uint8_t addr = 0;

static bool writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool readRegs(uint8_t reg, uint8_t* buf, uint8_t n) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, n) != n) return false;
  for (uint8_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

static bool probe(uint8_t a, uint8_t idReg, uint8_t idWant) {
  addr = a;
  uint8_t id = 0;
  if (readRegs(idReg, &id, 1) && id == idWant) return true;
  addr = 0;
  return false;
}

uint8_t imuAddress() { return addr; }

void imuScan(Print& out) {
  out.print("[imu] I2C devices found:");
  int n = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { out.printf(" 0x%02X", a); n++; }
  }
  out.println(n ? "" : " none (check SDA/SCL/3V3/GND)");
}

#if defined(IMU_BMI160)
// ── BMI160 ──────────────────────────────────────────────────────────────
// Registers from the Bosch BMI160 datasheet.
namespace {
const uint8_t REG_CHIP_ID = 0x00, CHIP_ID = 0xD1;
const uint8_t REG_PMU_STATUS = 0x03;
const uint8_t REG_DATA_GYR = 0x0C;   // 0x0C..0x11 gyro, 0x12..0x17 accel, little-endian
const uint8_t REG_ACC_CONF = 0x40, REG_ACC_RANGE = 0x41;
const uint8_t REG_GYR_CONF = 0x42, REG_GYR_RANGE = 0x43;
const uint8_t REG_CMD = 0x7E;
const float ACC_LSB_PER_G = 4096.0f;     // +/-8 g
const float GYR_LSB_PER_DPS = 32.8f;     // +/-1000 deg/s
}

const char* imuName() { return "BMI160"; }

bool imuBegin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);
  // SA0/SDO high -> 0x69 (most GY-BMI160 boards), low -> 0x68.
  if (!probe(0x69, REG_CHIP_ID, CHIP_ID) && !probe(0x68, REG_CHIP_ID, CHIP_ID)) return false;

  writeReg(REG_CMD, 0xB6);            // soft reset
  delay(100);
  writeReg(REG_ACC_CONF, 0x28);       // 100 Hz, normal filter
  delay(2);
  writeReg(REG_ACC_RANGE, 0x08);      // +/-8 g: a fall impact easily exceeds 4 g
  delay(2);
  writeReg(REG_GYR_CONF, 0x28);       // 100 Hz, normal filter
  delay(2);
  writeReg(REG_GYR_RANGE, 0x01);      // +/-1000 deg/s
  delay(2);
  writeReg(REG_CMD, 0x11);            // accel -> normal mode
  delay(10);
  writeReg(REG_CMD, 0x15);            // gyro -> normal mode (needs ~80 ms)
  delay(100);

  uint8_t pmu = 0;
  if (!readRegs(REG_PMU_STATUS, &pmu, 1)) return false;
  return ((pmu >> 4) & 0x3) == 1 && ((pmu >> 2) & 0x3) == 1;
}

bool imuRead(ImuSample& s) {
  if (!addr) return false;
  uint8_t b[12];
  if (!readRegs(REG_DATA_GYR, b, 12)) return false;
  auto v = [&](int i) { return (int16_t)((b[i + 1] << 8) | b[i]); };
  s.gx = v(0) / GYR_LSB_PER_DPS;
  s.gy = v(2) / GYR_LSB_PER_DPS;
  s.gz = v(4) / GYR_LSB_PER_DPS;
  s.ax = v(6) / ACC_LSB_PER_G;
  s.ay = v(8) / ACC_LSB_PER_G;
  s.az = v(10) / ACC_LSB_PER_G;
  return true;
}

#else
// ── MPU-6050 ────────────────────────────────────────────────────────────
const char* imuName() { return "MPU-6050"; }

bool imuBegin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);
  if (!probe(0x68, 0x75, 0x68) && !probe(0x69, 0x75, 0x68)) return false;   // WHO_AM_I
  writeReg(0x6B, 0x00);   // wake
  writeReg(0x1C, 0x10);   // accel +/-8 g (the old +/-2 g default clipped impacts below the 2.5 g threshold)
  writeReg(0x1B, 0x10);   // gyro +/-1000 deg/s
  return true;
}

bool imuRead(ImuSample& s) {
  if (!addr) return false;
  uint8_t b[14];
  if (!readRegs(0x3B, b, 14)) return false;   // accel, temp, gyro; big-endian
  auto v = [&](int i) { return (int16_t)((b[i] << 8) | b[i + 1]); };
  s.ax = v(0) / 4096.0f;
  s.ay = v(2) / 4096.0f;
  s.az = v(4) / 4096.0f;
  s.gx = v(8) / 32.8f;
  s.gy = v(10) / 32.8f;
  s.gz = v(12) / 32.8f;
  return true;
}
#endif

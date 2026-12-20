// Lifeline Pi: ESP32 pendant firmware. Same relay API as device/ (Pi).
// Research stream: a sampler task reads accel+gyro at 100 Hz and the net task POSTs every sample
// to the relay's /stream (Wi-Fi) or prints it for server/serial_bridge.py (USB, `make bridge`). The Research
// Studio plots it live. Set LIFELINE_STREAM 0 in secrets.h to turn the stream off.
// With HC-SR04s wired (pins.h) it is the EchoStep shoe pod: the same stream carries sonar ranges,
// the relay feeds them to its /sonar mapper, and the pod buzzes on trip warnings.
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>
#include <esp_random.h>
#include <esp_timer.h>

#include "Bmi160Fifo.h"
#include "FallDetector.h"
#include "pins.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#warning "include/secrets.h missing: using placeholders from secrets.example.h (offline mode)"
#include "secrets.example.h"
#endif
#ifndef LIFELINE_STREAM
#define LIFELINE_STREAM 1         // research stream on by default
#endif
#ifndef STREAM_TOKEN
#define STREAM_TOKEN ""           // must match the relay's LIFELINE_STREAM_TOKEN if that is set
#endif

static const uint32_t COUNTDOWN_MS = 15000;
static const uint32_t HOLD_MS = 1000;
static const uint32_t HEARTBEAT_MS = 60000;
static const uint32_t ACK_POLL_MS = 3000;
static const uint32_t ACK_TIMEOUT_MS = 600000;
static const uint32_t IMU_PERIOD_MS = 10;          // 100 Hz sampler task (fall detector + stream)
static const uint32_t SONAR_PERIOD_MS = 30;        // alternate the two sonars: ~16 Hz each
static const uint32_t SONAR_TIMEOUT_US = 25000;    // ~4.3 m
static const uint32_t STREAM_BATCH_MS = 200;       // Wi-Fi: POST /stream/{id}/frames 5x a second
static const float ACCEL_RANGE_G = 16.0f;          // falls reach well past 4 g: never clip the impact
static const float GYRO_RANGE_DPS = 2000.0f;

enum class State { Idle, Countdown, WaitingAck };
static State state = State::Idle;
static String pendingKind;
static float pendingPeak = 0;
static String alertId;
static uint32_t stateSince = 0, lastHeartbeat = 0, lastAckPoll = 0;
static bool imuOk = false;
static FallDetector detector;
static volatile bool fallPending = false;
static volatile float fallPeak = 0;

// ── Outputs ─────────────────────────────────────────────────────────────
// Buzzer volume: the active buzzer is fed a 20 kHz PWM (above hearing) and the duty cycle sets how
// much power it gets, so how loud it is. Set from the apps via the relay ("cfg" in stream/heartbeat
// replies, or "V vol test" lines from the USB bridge), kept in flash. Loudness is not linear in duty
// and varies by buzzer, so check the levels on the real part with the app's Test sound button.
static const uint32_t BUZZER_PWM_HZ = 20000;
static const uint8_t BUZZER_PWM_BITS = 10;
static const uint8_t ALARM_MIN_VOLUME = 25;   // the SOS / fall countdown is never quieter than this
static Preferences prefs;
static uint8_t volumePct = 100;
static int32_t lastTestSeq = -1;              // last test-sound request played (the relay only sends fresh ones)
static volatile int16_t pendingVol = -1;      // set by the net task / serial reader, applied in loop()
static volatile int32_t pendingTest = -1;
static uint32_t testStart = 0, testUntil = 0;

static uint32_t buzzerDuty(uint8_t pct) {
  if (pct == 0) return 0;
  float f = pct / 100.0f;
  return (uint32_t)(f * f * (1u << BUZZER_PWM_BITS) + 0.5f);   // squared: closer to how loudness is heard
}

static void buzz(bool on, uint8_t pct = volumePct) { ledcWrite(PIN_BUZZER, on ? buzzerDuty(pct) : 0); }

static void signal(bool on) {
  digitalWrite(PIN_LED, on);
  buzz(on, max(volumePct, ALARM_MIN_VOLUME));
  digitalWrite(PIN_VIBE, on);
}

static void chime() {
  for (int i = 0; i < 3; i++) { buzz(true); delay(80); buzz(false); delay(80); }
}

/** Settings from the relay: {"vol": 0-100, "test": n}. Safe to call from any task. */
static void takeCfg(JsonVariantConst cfg) {
  if (cfg.isNull()) return;
  if (!cfg["vol"].isNull()) pendingVol = constrain(cfg["vol"].as<int>(), 0, 100);
  if (!cfg["test"].isNull()) pendingTest = cfg["test"].as<int32_t>();
}

static int batteryPct() {
  // 100k/100k divider: 4.2 V -> 2.1 V. Returns -1 if nothing is wired (reads ~0).
  uint32_t mv = analogReadMilliVolts(PIN_BATT_ADC) * 2;
  if (mv < 2500) return -1;
  return constrain(map(mv, 3300, 4200, 0, 100), 0, 100);
}

// ── IMU: auto-detects BMI160 (0x68/0x69), LSM6DS3 family (0x6A/0x6B) or MPU-6050 (0x68) ──
// All configured for +/-16 g and +/-2000 dps. The BMI160 runs at its own 100 Hz ODR with its
// anti-alias filter (normal mode, ~40 Hz 3 dB) and is drained from its FIFO, so no sample is
// duplicated or missed by polling. LSM6DS3 / MPU-6050 are polled at 100 Hz (aliasing possible).
enum class Imu { None, Mpu6050, Lsm6ds3, Bmi160 };
static Imu imuType = Imu::None;
static uint8_t imuAddr = 0;

static const char* imuName() {
  switch (imuType) {
    case Imu::Bmi160: return "BMI160";
    case Imu::Lsm6ds3: return "LSM6DS3";
    case Imu::Mpu6050: return "MPU-6050";
    default: return "none";
  }
}

static bool i2cWrite(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

static int i2cRead8(uint8_t addr, uint8_t reg) {
  Wire.beginTransmission(addr); Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return -1;
  if (Wire.requestFrom(addr, (uint8_t)1) != 1) return -1;
  return Wire.read();
}

// BMI160 registers (Bosch datasheet BST-BMI160-DS000 / BMI160_driver bmi160_defs.h)
namespace bmi {
const uint8_t CHIP_ID = 0x00, CHIP_ID_VAL = 0xD1, ERR = 0x02, PMU_STATUS = 0x03, FIFO_LEN = 0x22,
              FIFO_DATA = 0x24, ACC_CONF = 0x40, ACC_RANGE = 0x41, GYR_CONF = 0x42, GYR_RANGE = 0x43,
              FIFO_CFG1 = 0x47, CMD = 0x7E;
const uint8_t CONF_100HZ_NORMAL = (0x02 << 4) | 0x08;   // bwp normal, ODR 100 Hz (acc and gyr)
const uint8_t RANGE_16G = 0x0C, RANGE_2000DPS = 0x00;
const uint8_t FIFO_GYR_ACC_HEADER = 0x80 | 0x40 | 0x10;  // gyr_en | acc_en | header_en
const uint8_t CMD_RESET = 0xB6, CMD_ACC_NORMAL = 0x11, CMD_GYR_NORMAL = 0x15, CMD_FIFO_FLUSH = 0xB0;
const float ACC_LSB_PER_G = 2048.0f, GYR_LSB_PER_DPS = 16.4f;
}  // namespace bmi

// Config writes made while the BMI160 is in suspend mode need >= 450 us between them or they are
// silently dropped (datasheet 3.2.4). A dropped ACC_RANGE leaves the default +-2 g, so every sample
// reads 8x too large and the sonar mapper never sees the shoe at rest. Wake first, then write each
// register with a gap and read it back.
static bool bmiSet(uint8_t a, uint8_t reg, uint8_t val) {
  for (int i = 0; i < 5; i++) {
    i2cWrite(a, reg, val);
    delay(2);
    if (i2cRead8(a, reg) == val) return true;
  }
  Serial.printf("[imu] BMI160 reg 0x%02X stuck (want 0x%02X, read 0x%02X)\n", reg, val, i2cRead8(a, reg));
  return false;
}

static bool bmiBegin(uint8_t a) {
  i2cWrite(a, bmi::CMD, bmi::CMD_RESET);
  delay(100);
  if (i2cRead8(a, bmi::CHIP_ID) != bmi::CHIP_ID_VAL) return false;
  i2cWrite(a, bmi::CMD, bmi::CMD_ACC_NORMAL);
  delay(10);
  i2cWrite(a, bmi::CMD, bmi::CMD_GYR_NORMAL);
  delay(100);                                        // gyro start-up is up to ~80 ms
  int pmu = i2cRead8(a, bmi::PMU_STATUS);
  if (pmu != 0x14) Serial.printf("[imu] BMI160 PMU_STATUS 0x%02X (want 0x14: acc+gyr normal), ERR 0x%02X\n",
                                 pmu, i2cRead8(a, bmi::ERR));
  bool ok = bmiSet(a, bmi::ACC_CONF, bmi::CONF_100HZ_NORMAL) & bmiSet(a, bmi::ACC_RANGE, bmi::RANGE_16G) &
            bmiSet(a, bmi::GYR_CONF, bmi::CONF_100HZ_NORMAL) & bmiSet(a, bmi::GYR_RANGE, bmi::RANGE_2000DPS) &
            bmiSet(a, bmi::FIFO_CFG1, bmi::FIFO_GYR_ACC_HEADER);
  if (!ok) Serial.println("[imu] BMI160 config incomplete: readings may be mis-scaled");
  i2cWrite(a, bmi::CMD, bmi::CMD_FIFO_FLUSH);
  delay(2);
  return true;
}

static bool imuBegin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);
  const uint8_t bmiAddrs[] = {0x68, 0x69};             // SDO to GND / to VDDIO
  for (uint8_t a : bmiAddrs) {
    if (i2cRead8(a, bmi::CHIP_ID) == bmi::CHIP_ID_VAL && bmiBegin(a)) {
      imuAddr = a; imuType = Imu::Bmi160;
      return true;
    }
  }
  const uint8_t lsmAddrs[] = {0x6A, 0x6B};
  for (uint8_t a : lsmAddrs) {
    int who = i2cRead8(a, 0x0F);                       // WHO_AM_I
    if (who == 0x69 || who == 0x6A || who == 0x6C) {   // LSM6DS3 / LSM6DS3TR-C / LSM6DSO
      imuAddr = a; imuType = Imu::Lsm6ds3;
      i2cWrite(a, 0x12, 0x44);                         // CTRL3_C: block data update + auto-increment
      i2cWrite(a, 0x11, 0x6C);                         // CTRL2_G: 416 Hz, +/-2000 dps (70 mdps/LSB)
      return i2cWrite(a, 0x10, 0x64);                  // CTRL1_XL: 416 Hz, +/-16 g (0.488 mg/LSB)
    }
  }
  if (!i2cWrite(0x68, 0x6B, 0x01)) return false;     // MPU-6050: wake, PLL on gyro X
  imuAddr = 0x68; imuType = Imu::Mpu6050;
  i2cWrite(0x68, 0x1A, 0x03);                        // DLPF 44 Hz (limits aliasing at 100 Hz polling)
  i2cWrite(0x68, 0x1B, 0x18);                        // gyro +/-2000 dps (16.4 LSB/dps)
  i2cWrite(0x68, 0x1C, 0x18);                        // accel +/-16 g   (2048 LSB/g)
  return true;
}

// Raw BMI160 counts -> g, deg/s in the body frame (pins.h IMU_X/Y/Z).
static void bmiScale(const int16_t g[3], const int16_t a[3], float& ax, float& ay, float& az,
                     float& gx, float& gy, float& gz) {
  float a0 = a[0] / bmi::ACC_LSB_PER_G, a1 = a[1] / bmi::ACC_LSB_PER_G, a2 = a[2] / bmi::ACC_LSB_PER_G;
  float g0 = g[0] / bmi::GYR_LSB_PER_DPS, g1 = g[1] / bmi::GYR_LSB_PER_DPS, g2 = g[2] / bmi::GYR_LSB_PER_DPS;
  ax = IMU_X(a0, a1, a2); ay = IMU_Y(a0, a1, a2); az = IMU_Z(a0, a1, a2);
  gx = IMU_X(g0, g1, g2); gy = IMU_Y(g0, g1, g2); gz = IMU_Z(g0, g1, g2);
}

// Drains the BMI160 FIFO into buf (I2C reads of <= 117 bytes: the Arduino Wire buffer is 128).
// Returns bytes read, or -1 on an I2C error.
static int bmiReadFifo(uint8_t* buf, int cap) {
  Wire.beginTransmission(imuAddr); Wire.write(bmi::FIFO_LEN);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(imuAddr, (uint8_t)2) != 2) return -1;
  int lo = Wire.read(), hi = Wire.read();
  int len = lo | ((hi & 0x07) << 8);                 // 11-bit byte count
  if (len > cap) len = cap;
  int got = 0;
  while (got < len) {
    uint8_t chunk = (uint8_t)min(117, len - got);
    Wire.beginTransmission(imuAddr); Wire.write(bmi::FIFO_DATA);
    if (Wire.endTransmission(false) != 0 || Wire.requestFrom(imuAddr, chunk) != chunk) return -1;
    for (int i = 0; i < chunk; i++) buf[got++] = Wire.read();
  }
  return got;
}

// Accel in g, gyro in deg/s, remapped to the body frame (pins.h IMU_X/Y/Z). Polled IMUs only.
static bool imuRead(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  const bool lsm = imuType == Imu::Lsm6ds3;
  const uint8_t n = lsm ? 12 : 14;
  Wire.beginTransmission(imuAddr);
  Wire.write(lsm ? 0x22 : 0x3B);                     // LSM: gyro then accel; MPU: accel, temp, gyro
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(imuAddr, n) != n) return false;
  int16_t r[7];
  for (int i = 0; i < n / 2; i++) {
    uint8_t x = Wire.read(), y = Wire.read();        // two statements: evaluation order is defined
    r[i] = lsm ? (int16_t)((y << 8) | x) : (int16_t)((x << 8) | y);   // LSM is little-endian
  }
  float a0, a1, a2, g0, g1, g2;
  if (lsm) {
    a0 = r[3] * 0.000488f; a1 = r[4] * 0.000488f; a2 = r[5] * 0.000488f;
    g0 = r[0] * 0.070f;    g1 = r[1] * 0.070f;    g2 = r[2] * 0.070f;
  } else {
    a0 = r[0] / 2048.0f; a1 = r[1] / 2048.0f; a2 = r[2] / 2048.0f;
    g0 = r[4] / 16.4f;   g1 = r[5] / 16.4f;   g2 = r[6] / 16.4f;   // r[3] = temperature
  }
  ax = IMU_X(a0, a1, a2); ay = IMU_Y(a0, a1, a2); az = IMU_Z(a0, a1, a2);
  gx = IMU_X(g0, g1, g2); gy = IMU_Y(g0, g1, g2); gz = IMU_Z(g0, g1, g2);
  return true;
}

// ── EchoStep: HC-SR04 sonars, interrupt-timed so the 100 Hz IMU loop never blocks ──
struct Sonar {
  uint8_t trig, echo;
  volatile uint32_t riseUs = 0, fallUs = 0;
  volatile bool rose = false, done = false;
  uint32_t firedUs = 0;
  bool waiting = false, present = false;
  uint16_t misses = 0;
};
static Sonar sonars[2] = {{PIN_SONAR1_TRIG, PIN_SONAR1_ECHO}, {PIN_SONAR2_TRIG, PIN_SONAR2_ECHO}};
static int16_t sonarMm[2] = {-1, -1};   // latest unreported reading: -1 none, 0 no echo, else mm
static portMUX_TYPE sonarMux = portMUX_INITIALIZER_UNLOCKED;
static uint8_t sonarNext = 0;
static uint32_t lastSonar = 0;
static bool shoeMode = false;           // at least one HC-SR04 answered at boot

static void IRAM_ATTR echoIsr(void* arg) {
  Sonar* s = static_cast<Sonar*>(arg);
  if (digitalRead(s->echo)) { s->riseUs = micros(); s->rose = true; }
  else if (s->rose) { s->fallUs = micros(); s->done = true; }
}

static void sonarFire(Sonar& s) {
  s.rose = false; s.done = false;
  digitalWrite(s.trig, HIGH); delayMicroseconds(10); digitalWrite(s.trig, LOW);
  s.firedUs = micros(); s.waiting = true;
}

// Returns true when the ping finished; mm = 0 for no echo, -1 if the sensor never answered.
static bool sonarPoll(Sonar& s, int16_t& mm) {
  if (!s.waiting) return false;
  uint32_t el = micros() - s.firedUs;
  if (s.done) {
    s.waiting = false;
    uint32_t us = s.fallUs - s.riseUs;
    mm = us >= SONAR_TIMEOUT_US ? 0 : (int16_t)(us * 0.1715f);   // 343 m/s, there and back
    s.misses = 0;
    return true;
  }
  if (el > SONAR_TIMEOUT_US + 15000) {   // HC-SR04 holds ECHO high ~38 ms when nothing returns
    s.waiting = false;
    mm = s.rose ? 0 : -1;
    if (!s.rose && ++s.misses > 20) s.present = false;
    return true;
  }
  return false;
}

static void sonarBegin() {
  for (auto& s : sonars) {
    pinMode(s.trig, OUTPUT); digitalWrite(s.trig, LOW);
    pinMode(s.echo, INPUT);
    attachInterruptArg(digitalPinToInterrupt(s.echo), echoIsr, &s, CHANGE);
    // probe: a connected HC-SR04 always raises ECHO shortly after a trigger
    for (int i = 0; i < 3 && !s.present; i++) {
      sonarFire(s);
      int16_t mm;
      uint32_t t0 = millis();
      while (!sonarPoll(s, mm) && millis() - t0 < 60) delay(1);
      s.present = s.rose;
      delay(20);
    }
  }
  shoeMode = sonars[0].present || sonars[1].present;
}

static void sonarTick(uint32_t now) {
  for (int i = 0; i < 2; i++) {
    int16_t mm;
    if (sonarPoll(sonars[i], mm) && sonars[i].present) {
      portENTER_CRITICAL(&sonarMux); sonarMm[i] = mm; portEXIT_CRITICAL(&sonarMux);
    }
  }
  if (now - lastSonar < SONAR_PERIOD_MS) return;
  lastSonar = now;
  for (int k = 0; k < 2; k++) {          // fire the next present sensor that is idle
    Sonar& s = sonars[(sonarNext + k) % 2];
    if (s.present && !s.waiting && !sonars[(sonarNext + k + 1) % 2].waiting) {
      sonarFire(s);
      sonarNext = (sonarNext + k + 1) % 2;
      break;
    }
  }
}

// ── Network ─────────────────────────────────────────────────────────────
static void wifiEnsure() {
  static bool started = false;
  static uint32_t lastTry = 0;
  wl_status_t st = WiFi.status();
  if (st == WL_CONNECTED) return;
  if (!started) {
    started = true;
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
      Serial.printf("[wifi] disconnected, reason %d\n", info.wifi_sta_disconnected.reason);
    }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
      Serial.printf("[wifi] connected, IP %s\n", IPAddress(info.got_ip.ip_info.ip.addr).toString().c_str());
    }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
    int n = WiFi.scanNetworks();
    bool seen = false;
    for (int i = 0; i < n; i++) {
      if (WiFi.SSID(i) == WIFI_SSID) {
        seen = true;
        Serial.printf("[wifi] found %s: ch %d, rssi %d, auth %d\n", WIFI_SSID, (int)WiFi.channel(i), (int)WiFi.RSSI(i), (int)WiFi.encryptionType(i));
      }
    }
    if (!seen) {
      Serial.printf("[wifi] %s NOT visible. 2.4 GHz only: hotspot needs Maximize Compatibility. Seen:", WIFI_SSID);
      for (int i = 0; i < n; i++) Serial.printf(" '%s'", WiFi.SSID(i).c_str());
      Serial.println();
    }
    WiFi.scanDelete();
  } else if (millis() - lastTry < 20000 || st == WL_IDLE_STATUS) {
    return;                               // auto-reconnect is already trying
  }
  lastTry = millis();
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

// ── USB tether: server/serial_bridge.py on the laptop forwards our requests to the relay ──
// Lines from us:   "@{\"id\":n,\"m\":\"POST\",\"p\":\"/alerts\",\"b\":{...}}"  (HTTP request)
//                  "F t ax ay az gx gy gz r1 r2"  (EchoStep sample, ints: mg, cdps, mm)
// Lines to us:     "#bridge"  (bridge alive)   "<{\"id\":n,\"code\":201,\"body\":\"...\"}"  (response)
//                  "W label"  (trip warning: buzz)
//                  "V vol test"  (buzzer volume 0-100 and test-sound request id; -1 = no change)
static uint32_t bridgeSeen = 0;
static uint32_t tunnelId = 0;
static String tunnelReply;
static uint32_t warnUntil = 0, warnStart = 0;

static bool bridgeUp() { return bridgeSeen && millis() - bridgeSeen < 5000; }

static void tripWarning(const String& label) {
  Serial.printf("[echostep] %s\n", label.c_str());
  warnStart = millis();
  warnUntil = warnStart + 520;           // two short buzzes, driven from loop()
}

static void serialPoll() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (line.length() < 2048) line += c; continue; }
    if (line.startsWith("#bridge")) bridgeSeen = millis();
    else if (line.startsWith("<")) tunnelReply = line.substring(1);
    else if (line.startsWith("W ")) tripWarning(line.substring(2));
    else if (line.startsWith("V ")) {            // "V vol test" from the bridge (vol -1 = unchanged)
      int vol = -1; long test = -1;
      if (sscanf(line.c_str() + 2, "%d %ld", &vol, &test) == 2) {
        if (vol >= 0) pendingVol = constrain(vol, 0, 100);
        if (test >= 0) pendingTest = test;
      }
    }
    line = "";
  }
}

static int tunnelJson(const char* method, const String& path, const String& body, String& out) {
  JsonDocument req;
  uint32_t id = ++tunnelId;
  req["id"] = id; req["m"] = method; req["p"] = path;
  if (body.length()) req["b"] = serialized(body);
  tunnelReply = "";
  String line = "@";
  serializeJson(req, line);
  line += '\n';
  Serial.print(line);                    // one write: the net task prints stream lines concurrently
  uint32_t t0 = millis();
  while (millis() - t0 < 6000) {
    serialPoll();
    if (tunnelReply.length()) {
      JsonDocument r;
      if (!deserializeJson(r, tunnelReply) && r["id"] == id) {
        out = r["body"].as<String>();
        return r["code"] | -1;
      }
      tunnelReply = "";
    }
    delay(2);
  }
  return -1;
}

static int httpJson(const char* method, const String& path, const String& body, String& out) {
  if (WiFi.status() != WL_CONNECTED) return bridgeUp() ? tunnelJson(method, path, body, out) : -1;
  HTTPClient http;
  http.setTimeout(5000);
  http.begin(String(RELAY_URL) + path);   // for https ngrok URLs this uses the default (insecure) client
  http.addHeader("Content-Type", "application/json");
  int code = strcmp(method, "GET") == 0 ? http.GET() : http.POST(body);
  if (code > 0) out = http.getString();
  http.end();
  return code;
}

static bool sendAlert(const String& kind, float peak) {
  JsonDocument doc;
  doc["device_id"] = DEVICE_ID;
  doc["kind"] = kind;
  int b = batteryPct();
  if (b >= 0) doc["battery_pct"] = b;
  if (peak > 0) doc["peak_g"] = peak;
  String body, resp;
  serializeJson(doc, body);
  for (int attempt = 0; attempt < 4; attempt++) {
    int code = httpJson("POST", "/alerts", body, resp);
    if (code == 201 || code == 200) {
      JsonDocument r;
      if (!deserializeJson(r, resp)) alertId = r["id"].as<String>();
      Serial.printf("[alert] sent %s id=%s\n", kind.c_str(), alertId.c_str());
      return true;
    }
    Serial.printf("[alert] send failed (%d), retry\n", code);
    delay(1000 << attempt);
  }
  return false;
}

static void heartbeat() {
  JsonDocument doc;
  doc["device_id"] = DEVICE_ID;
  int b = batteryPct();
  if (b >= 0) doc["battery_pct"] = b;
  if (WiFi.status() == WL_CONNECTED) doc["wifi_rssi"] = WiFi.RSSI();
  doc["uptime_s"] = millis() / 1000;
  doc["volume"] = volumePct;
  String body, resp;
  serializeJson(doc, body);
  if (httpJson("POST", String("/devices/") + DEVICE_ID + "/heartbeat", body, resp) == 200) {
    JsonDocument r;
    if (!deserializeJson(r, resp)) takeCfg(r["cfg"]);
  }
}

static String alertStatus() {
  String resp;
  if (httpJson("GET", "/alerts/" + alertId, "", resp) != 200) return "";
  JsonDocument r;
  if (deserializeJson(r, resp)) return "";
  return r["status"].as<String>();
}

// ── Research stream: sampler task (core 1) -> ring buffer -> net task (core 0) ──────────
// Each sample carries an acquisition index (gaps = lost samples, wherever they were lost) and the
// esp_timer clock in microseconds, so the relay can measure rate, jitter and loss honestly.
struct Sample { uint32_t idx; int64_t tUs; int16_t a[3]; int32_t g[3]; int16_t r[2]; };  // mg, cdps, mm
static const int RING = 1024;                       // ~10 s at 100 Hz: rides out slow POSTs
static Sample ring[RING];
static uint32_t ringHead = 0, ringTail = 0, ringDropped = 0;   // guarded by ringMux
static portMUX_TYPE ringMux = portMUX_INITIALIZER_UNLOCKED;
static uint32_t bootId = 0;

static void pushSample(const Sample& f) {
  portENTER_CRITICAL(&ringMux);
  ring[ringHead % RING] = f;
  ringHead++;
  if (ringHead - ringTail > RING) { ringTail = ringHead - RING; ringDropped++; }   // drop oldest
  portEXIT_CRITICAL(&ringMux);
}

// Copy up to max samples starting at the tail without consuming them; returns the tail used.
static uint32_t peekSamples(Sample* out, int max, int& n) {
  portENTER_CRITICAL(&ringMux);
  uint32_t tail = ringTail;
  n = 0;
  while (n < max && tail + n != ringHead) { out[n] = ring[(tail + n) % RING]; n++; }
  portEXIT_CRITICAL(&ringMux);
  return tail;
}

static void consumeSamples(uint32_t tail, int n) {
  portENTER_CRITICAL(&ringMux);
  if (ringTail - tail < (uint32_t)n) ringTail = tail + n;   // the sampler may have moved it already
  portEXIT_CRITICAL(&ringMux);
}

static void handleSample(uint32_t idx, int64_t t, float ax, float ay, float az, float gx, float gy, float gz) {
  // Heel strikes look like falls, so the fall detector only runs when worn as a pendant.
  if (!shoeMode && !fallPending && detector.update(t / 1e6f, ax, ay, az)) {
    fallPeak = detector.peakG(); fallPending = true;
  }
  if (!LIFELINE_STREAM && !shoeMode) return;
  Sample f{idx, t, {(int16_t)lroundf(ax * 1000), (int16_t)lroundf(ay * 1000), (int16_t)lroundf(az * 1000)},
           {(int32_t)lroundf(gx * 100), (int32_t)lroundf(gy * 100), (int32_t)lroundf(gz * 100)}, {-1, -1}};
  portENTER_CRITICAL(&sonarMux);
  f.r[0] = sonarMm[0]; f.r[1] = sonarMm[1]; sonarMm[0] = sonarMm[1] = -1;
  portEXIT_CRITICAL(&sonarMux);
  pushSample(f);
}

// Polled IMUs: t_us is the moment of the I2C read, so the relay's jitter figures are real.
static void pollLoop() {
  TickType_t wake = xTaskGetTickCount();
  uint32_t idx = 0;
  for (;;) {
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(IMU_PERIOD_MS));
    float ax, ay, az, gx, gy, gz;
    int64_t t = esp_timer_get_time();
    idx++;                                           // counts attempts: a failed read is a lost sample
    if (imuRead(ax, ay, az, gx, gy, gz)) handleSample(idx, t, ax, ay, az, gx, gy, gz);
  }
}

// BMI160: samples come from the sensor's own 100 Hz clock via the FIFO. t_us is RECONSTRUCTED:
// the newest frame gets the read time and earlier frames are spaced by the measured ODR period
// (a slow average of read-to-read time / frames), so dt jitter in the QC panel reflects that
// estimate, not acquisition timing. FIFO overflow arrives as a skip frame and becomes an idx gap.
static void fifoLoop() {
  static uint8_t buf[1040];
  TickType_t wake = xTaskGetTickCount();
  uint32_t idx = 0;
  float periodUs = 10000.0f;
  int64_t lastRead = 0;
  for (;;) {
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(40));      // ~4 frames per read; FIFO holds ~78
    int n = bmiReadFifo(buf, sizeof buf);
    int64_t tRead = esp_timer_get_time();
    if (n <= 0) continue;
    size_t frames = 0;
    bmi160::FifoResult cnt = bmi160::parseFifo(buf, n, [&](const int16_t*, const int16_t*) { frames++; });
    if (lastRead && frames && cnt.skipped == 0 && !cnt.corrupt) {
      float p = (tRead - lastRead) / (float)frames;
      if (p > 8000 && p < 12000) periodUs += 0.02f * (p - periodUs);   // ODR tolerance is a few %
    }
    lastRead = tRead;
    idx += cnt.skipped;
    size_t k = 0;
    bmi160::parseFifo(buf, n, [&](const int16_t* g, const int16_t* a) {
      float ax, ay, az, gx, gy, gz;
      bmiScale(g, a, ax, ay, az, gx, gy, gz);
      int64_t t = tRead - (int64_t)((frames - 1 - k) * periodUs);
      handleSample(++idx, t, ax, ay, az, gx, gy, gz);
      k++;
    });
    if (cnt.corrupt) {                               // lost frame alignment: start clean
      Serial.println("[imu] BMI160 FIFO desync, flushing");
      i2cWrite(imuAddr, bmi::CMD, bmi::CMD_FIFO_FLUSH);
      idx += 4;                                      // ~one read period lost (approximate)
    }
  }
}

static void samplerTask(void*) {
  if (imuType == Imu::Bmi160) fifoLoop();
  else pollLoop();
}

static int postStream(HTTPClient& http, WiFiClient& plain, WiFiClientSecure& tls, const String& url,
                      const Sample* b, int n, String& resp) {
  String body;
  body.reserve(160 + n * 80);
  body += "{\"imu\":\""; body += imuName();
  body += "\",\"accel_range_g\":"; body += ACCEL_RANGE_G;
  body += ",\"gyro_range_dps\":"; body += GYRO_RANGE_DPS;
  body += ",\"dropped\":"; body += ringDropped;
  body += ",\"boot\":"; body += bootId;
  body += shoeMode ? ",\"sonar\":true" : ",\"sonar\":false";
  body += imuType == Imu::Bmi160 ? ",\"timing\":\"fifo\"" : ",\"timing\":\"polled\"";
  body += ",\"samples\":[";
  char buf[128];
  for (int i = 0; i < n; i++) {
    const Sample& f = b[i];
    snprintf(buf, sizeof buf, "%s[%lu,%lld,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.1f,%.1f]", i ? "," : "",
             (unsigned long)f.idx, (long long)f.tUs, f.a[0] / 1000.0f, f.a[1] / 1000.0f, f.a[2] / 1000.0f,
             f.g[0] / 100.0f, f.g[1] / 100.0f, f.g[2] / 100.0f,
             f.r[0] < 0 ? -1.0f : f.r[0] / 10.0f, f.r[1] < 0 ? -1.0f : f.r[1] / 10.0f);
    body += buf;
  }
  body += "]}";
  http.setReuse(true);
  http.setTimeout(3000);
  bool ok = url.startsWith("https") ? http.begin(tls, url) : http.begin(plain, url);
  if (!ok) return -1;
  http.addHeader("Content-Type", "application/json");
  if (strlen(STREAM_TOKEN)) http.addHeader("X-Stream-Token", STREAM_TOKEN);
  int code = http.POST(body);
  if (code > 0) resp = http.getString();
  http.end();
  return code;
}

static void netTask(void*) {
  HTTPClient http;
  WiFiClient plain;
  WiFiClientSecure tls;
  tls.setInsecure();   // encrypts but does not verify the relay's certificate; pin a CA for real use
  String url = String(RELAY_URL) + "/stream/" + DEVICE_ID + "/frames";
  static Sample batch[120];
  uint32_t lastHdr = 0;
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(STREAM_BATCH_MS));
    int n;
    uint32_t tail = peekSamples(batch, 120, n);
    if (!n) continue;
    if (WiFi.status() == WL_CONNECTED) {
      String resp;
      int code = postStream(http, plain, tls, url, batch, n, resp);
      if (code == 200) {
        consumeSamples(tail, n);
        JsonDocument r;
        if (!deserializeJson(r, resp)) {
          if (!r["warn"].isNull()) tripWarning(r["warn"]["label"].as<String>());
          takeCfg(r["cfg"]);
        }
      } else if (code == 401 || code == 422) {
        consumeSamples(tail, n);                 // will never succeed: don't wedge the ring
        Serial.printf("[stream] relay refused batch (%d)\n", code);
      }                                          // else keep the samples and retry next round
    } else if (bridgeUp()) {
      if (millis() - lastHdr > 1000) {           // header for the bridge: boot imu ranges dropped sonar
        lastHdr = millis();
        Serial.printf("H %lu %s %.0f %.0f %lu %d %s\n", (unsigned long)bootId, imuName(), ACCEL_RANGE_G,
                      GYRO_RANGE_DPS, (unsigned long)ringDropped, shoeMode ? 1 : 0,
                      imuType == Imu::Bmi160 ? "fifo" : "polled");
      }
      char line[112];
      for (int i = 0; i < n; i++) {
        const Sample& f = batch[i];
        snprintf(line, sizeof line, "S %lu %lld %d %d %d %ld %ld %ld %d %d\n", (unsigned long)f.idx,
                 (long long)f.tUs, f.a[0], f.a[1], f.a[2], (long)f.g[0], (long)f.g[1], (long)f.g[2], f.r[0], f.r[1]);
        Serial.print(line);
      }
      consumeSamples(tail, n);
    }                                            // no link at all: the ring overflows and counts drops
  }
}

// ── Sound settings from the apps (applied here, on the loop task, so only one task drives the buzzer) ──
static void applySoundSettings(uint32_t now) {
  int16_t v = pendingVol;
  if (v >= 0) {
    pendingVol = -1;
    if (v != volumePct) {
      volumePct = v;
      prefs.putUChar("volume", volumePct);
      Serial.printf("[sound] volume %u%%\n", volumePct);
      lastHeartbeat = now - HEARTBEAT_MS + 1000;   // report the new level to the relay within a second
    }
  }
  int32_t t = pendingTest;
  if (t >= 0) {
    pendingTest = -1;
    if (t != lastTestSeq && state == State::Idle) {
      testStart = now; testUntil = now + 900;
      Serial.printf("[sound] test at %u%%\n", volumePct);
    }
    lastTestSeq = t;
  }
}

// ── State machine ───────────────────────────────────────────────────────
static void trigger(const char* kind, float peak = 0) {
  if (state != State::Idle) return;
  pendingKind = kind; pendingPeak = peak;
  state = State::Countdown; stateSince = millis();
  Serial.printf("[alert] %s detected, sending in %lus unless cancelled\n", kind, COUNTDOWN_MS / 1000);
}

static void handleButton() {
  static bool wasDown = false, holdFired = false;
  static uint32_t downAt = 0;
  bool down = digitalRead(PIN_BUTTON) == LOW;
  uint32_t now = millis();
  if (down && !wasDown) { downAt = now; holdFired = false; }
  if (down && !holdFired && now - downAt >= HOLD_MS && state == State::Idle) { holdFired = true; trigger("sos"); }
  if (!down && wasDown && !holdFired && now - downAt > 30 && state == State::Countdown) {
    state = State::Idle; signal(false);
    Serial.println("[alert] cancelled by wearer");
  }
  wasDown = down;
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT); pinMode(PIN_VIBE, OUTPUT);
  ledcAttach(PIN_BUZZER, BUZZER_PWM_HZ, BUZZER_PWM_BITS);
  prefs.begin("lifeline", false);
  volumePct = prefs.getUChar("volume", 100);
  signal(false);
  imuOk = imuBegin();
  sonarBegin();
  bootId = esp_random();
  Serial.printf("[sound] volume %u%%\n", volumePct);
  Serial.printf("\nLifeline ESP32 %s | IMU %s | sonar #1 %s #2 %s | %s | relay %s\n", DEVICE_ID,
                imuOk ? imuName() : "NOT FOUND", sonars[0].present ? "ok" : "-", sonars[1].present ? "ok" : "-",
                shoeMode ? "EchoStep shoe mode" : "pendant mode", RELAY_URL);
  if (strcmp(WIFI_SSID, "your-wifi-or-hotspot") != 0) wifiEnsure();
  else Serial.println("[wifi] no secrets.h: waiting for the USB bridge (make bridge)");
  if (imuOk) xTaskCreatePinnedToCore(samplerTask, "imu", 4096, nullptr, 3, nullptr, 1);
  xTaskCreatePinnedToCore(netTask, "net", 8192, nullptr, 1, nullptr, 0);
  chime();
}

void loop() {
  uint32_t now = millis();
  if (strcmp(WIFI_SSID, "your-wifi-or-hotspot") != 0) wifiEnsure();
  serialPoll();
  handleButton();
  if (shoeMode) sonarTick(now);

  if (fallPending) {                             // set by the sampler task
    trigger("fall", fallPeak);
    fallPending = false;
  }

  applySoundSettings(now);

  if (warnUntil && state == State::Idle) {       // trip warning: two short buzzes
    uint32_t e = now - warnStart;
    bool on = now < warnUntil && ((e < 160) || (e > 300 && e < 460));
    buzz(on); digitalWrite(PIN_VIBE, on);
    if (now >= warnUntil) warnUntil = 0;
  }

  if (testUntil && state == State::Idle && !warnUntil) {   // test sound: three beeps at the set volume
    uint32_t e = now - testStart;
    buzz(now < testUntil && (e % 300) < 160);
    if (now >= testUntil) { testUntil = 0; buzz(false); }
  }

  switch (state) {
    case State::Idle: break;
    case State::Countdown:
      signal(((now - stateSince) / 250) % 2 == 0);
      if (now - stateSince >= COUNTDOWN_MS) {
        signal(false);
        if (sendAlert(pendingKind, pendingPeak)) { state = State::WaitingAck; stateSince = now; }
        else { Serial.println("[alert] relay unreachable"); state = State::Idle; }
      }
      break;
    case State::WaitingAck:
      if (now - lastAckPoll >= ACK_POLL_MS) {
        lastAckPoll = now;
        String s = alertStatus();
        if (s == "acknowledged" || s == "resolved") { Serial.println("[alert] caregiver acknowledged"); chime(); state = State::Idle; }
      }
      if (now - stateSince > ACK_TIMEOUT_MS) state = State::Idle;
      break;
  }

  if ((WiFi.status() == WL_CONNECTED || bridgeUp()) && (lastHeartbeat == 0 || now - lastHeartbeat >= HEARTBEAT_MS)) {
    lastHeartbeat = now;
    heartbeat();
  }
}

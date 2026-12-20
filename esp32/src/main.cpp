// Lifeline Pi: ESP32 pendant firmware. Same relay API as device/ (Pi).
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <Wire.h>

#include "FallDetector.h"
#include "pins.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#warning "include/secrets.h missing: using placeholders from secrets.example.h (offline mode)"
#include "secrets.example.h"
#endif

static const uint8_t MPU_ADDR = 0x68;
static const uint32_t COUNTDOWN_MS = 15000;
static const uint32_t HOLD_MS = 1000;
static const uint32_t HEARTBEAT_MS = 60000;
static const uint32_t ACK_POLL_MS = 3000;
static const uint32_t ACK_TIMEOUT_MS = 600000;

enum class State { Idle, Countdown, WaitingAck };
static State state = State::Idle;
static String pendingKind;
static float pendingPeak = 0;
static String alertId;
static uint32_t stateSince = 0, lastHeartbeat = 0, lastAckPoll = 0;
static bool imuOk = false;
static FallDetector detector;

// ── Outputs ─────────────────────────────────────────────────────────────
static void signal(bool on) {
  digitalWrite(PIN_LED, on);
  digitalWrite(PIN_BUZZER, on);
  digitalWrite(PIN_VIBE, on);
}

static void chime() {
  for (int i = 0; i < 3; i++) { digitalWrite(PIN_BUZZER, HIGH); delay(80); digitalWrite(PIN_BUZZER, LOW); delay(80); }
}

static int batteryPct() {
  // 100k/100k divider: 4.2 V -> 2.1 V. Returns -1 if nothing is wired (reads ~0).
  uint32_t mv = analogReadMilliVolts(PIN_BATT_ADC) * 2;
  if (mv < 2500) return -1;
  return constrain(map(mv, 3300, 4200, 0, 100), 0, 100);
}

// ── IMU: auto-detects LSM6DS3 family (0x6A/0x6B) or MPU-6050 (0x68), +/-2 g ──
enum class Imu { None, Mpu6050, Lsm6ds3 };
static Imu imuType = Imu::None;
static uint8_t imuAddr = 0;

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

static bool imuBegin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  const uint8_t lsmAddrs[] = {0x6A, 0x6B};
  for (uint8_t a : lsmAddrs) {
    int who = i2cRead8(a, 0x0F);                       // WHO_AM_I
    if (who == 0x69 || who == 0x6A || who == 0x6C) {   // LSM6DS3 / LSM6DS3TR-C / LSM6DSO
      imuAddr = a; imuType = Imu::Lsm6ds3;
      i2cWrite(a, 0x12, 0x44);                         // CTRL3_C: block data update + auto-increment
      return i2cWrite(a, 0x10, 0x40);                  // CTRL1_XL: 104 Hz, +/-2 g
    }
  }
  if (i2cWrite(MPU_ADDR, 0x6B, 0)) { imuAddr = MPU_ADDR; imuType = Imu::Mpu6050; return true; }  // wake MPU-6050
  return false;
}

static bool imuRead(float& ax, float& ay, float& az) {
  const bool lsm = imuType == Imu::Lsm6ds3;
  Wire.beginTransmission(imuAddr);
  Wire.write(lsm ? 0x28 : 0x3B);                       // first accel register
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(imuAddr, (uint8_t)6) != 6) return false;
  int16_t r[3];
  for (auto& v : r) {
    uint8_t a = Wire.read(), b = Wire.read();
    v = lsm ? (int16_t)((b << 8) | a) : (int16_t)((a << 8) | b);  // LSM is little-endian
  }
  const float lsbPerG = lsm ? 16393.4f : 16384.0f;     // LSM6DS3: 0.061 mg/LSB at +/-2 g
  ax = r[0] / lsbPerG; ay = r[1] / lsbPerG; az = r[2] / lsbPerG;
  return true;
}

// ── Network ─────────────────────────────────────────────────────────────
static void wifiEnsure() {
  if (WiFi.status() == WL_CONNECTED) return;
  static uint32_t lastTry = 0;
  if (lastTry && millis() - lastTry < 10000) return;
  lastTry = millis();
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

static int httpJson(const char* method, const String& path, const String& body, String& out) {
  if (WiFi.status() != WL_CONNECTED) return -1;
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
  doc["wifi_rssi"] = WiFi.RSSI();
  doc["uptime_s"] = millis() / 1000;
  String body, resp;
  serializeJson(doc, body);
  httpJson("POST", String("/devices/") + DEVICE_ID + "/heartbeat", body, resp);
}

static String alertStatus() {
  String resp;
  if (httpJson("GET", "/alerts/" + alertId, "", resp) != 200) return "";
  JsonDocument r;
  if (deserializeJson(r, resp)) return "";
  return r["status"].as<String>();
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
  pinMode(PIN_LED, OUTPUT); pinMode(PIN_BUZZER, OUTPUT); pinMode(PIN_VIBE, OUTPUT);
  signal(false);
  imuOk = imuBegin();
  Serial.printf("\nLifeline ESP32 %s | IMU %s | relay %s\n", DEVICE_ID, !imuOk ? "NOT FOUND" : imuType == Imu::Lsm6ds3 ? "LSM6DS3 ok" : "MPU-6050 ok", RELAY_URL);
  wifiEnsure();
  chime();
}

void loop() {
  static uint32_t lastSample = 0;
  uint32_t now = millis();
  wifiEnsure();
  handleButton();

  if (imuOk && now - lastSample >= 20) {   // 50 Hz
    lastSample = now;
    float ax, ay, az;
    if (imuRead(ax, ay, az) && detector.update(now / 1000.0f, ax, ay, az)) trigger("fall", detector.peakG());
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

  if (WiFi.status() == WL_CONNECTED && (lastHeartbeat == 0 || now - lastHeartbeat >= HEARTBEAT_MS)) {
    lastHeartbeat = now;
    heartbeat();
  }
}

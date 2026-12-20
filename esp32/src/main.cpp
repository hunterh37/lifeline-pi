// Lifeline Pi: ESP32 pendant firmware. Same relay API as device/ (Pi).
// With HC-SR04s wired (pins.h) it becomes the EchoStep shoe pod: it streams IMU + sonar to the
// relay's /sonar mapper (Wi-Fi, or USB via server/serial_bridge.py) and buzzes on trip warnings.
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
static const uint32_t IMU_PERIOD_MS = 10;          // 100 Hz (fall detector + EchoStep stream)
static const uint32_t SONAR_PERIOD_MS = 30;        // alternate the two sonars: ~16 Hz each
static const uint32_t SONAR_TIMEOUT_US = 25000;    // ~4.3 m
static const uint32_t STREAM_BATCH_MS = 200;       // Wi-Fi: POST /sonar/{id}/frames 5x a second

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

// ── IMU (MPU-6050, raw registers, +/-2 g) ───────────────────────────────
static bool imuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool imuBegin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);
  if (!imuWrite(0x6B, 0x01)) return false;   // wake, PLL on gyro X
  imuWrite(0x1A, 0x03);                      // DLPF 44 Hz
  imuWrite(0x1B, 0x08);                      // gyro +/-500 dps  (65.5 LSB/dps)
  imuWrite(0x1C, 0x08);                      // accel +/-4 g     (8192 LSB/g): heel strikes exceed 2 g
  return true;
}

// Accel in g, gyro in deg/s, already remapped to the shoe body frame (pins.h IMU_X/Y/Z).
static bool imuRead(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU_ADDR, (uint8_t)14) != 14) return false;
  int16_t r[7];
  for (auto& v : r) v = (Wire.read() << 8) | Wire.read();
  float a0 = r[0] / 8192.0f, a1 = r[1] / 8192.0f, a2 = r[2] / 8192.0f;
  float g0 = r[4] / 65.5f, g1 = r[5] / 65.5f, g2 = r[6] / 65.5f;   // r[3] = temperature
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
    if (sonarPoll(sonars[i], mm) && sonars[i].present) sonarMm[i] = mm;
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
  if (WiFi.status() == WL_CONNECTED) return;
  static uint32_t lastTry = 0;
  if (lastTry && millis() - lastTry < 10000) return;
  lastTry = millis();
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

// ── USB tether: server/serial_bridge.py on the laptop forwards our requests to the relay ──
// Lines from us:   "@{\"id\":n,\"m\":\"POST\",\"p\":\"/alerts\",\"b\":{...}}"  (HTTP request)
//                  "F t ax ay az gx gy gz r1 r2"  (EchoStep sample, ints: mg, cdps, mm)
// Lines to us:     "#bridge"  (bridge alive)   "<{\"id\":n,\"code\":201,\"body\":\"...\"}"  (response)
//                  "W label"  (trip warning: buzz)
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
    line = "";
  }
}

static int tunnelJson(const char* method, const String& path, const String& body, String& out) {
  JsonDocument req;
  uint32_t id = ++tunnelId;
  req["id"] = id; req["m"] = method; req["p"] = path;
  if (body.length()) req["b"] = serialized(body);
  tunnelReply = "";
  Serial.print('@'); serializeJson(req, Serial); Serial.println();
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

// ── EchoStep stream: samples go to the relay over Wi-Fi (batched, on core 0) or USB serial ──
struct Frame { uint32_t t; int16_t a[3]; int16_t g[3]; int16_t r[2]; };   // mg, cdps, mm
static const int RING = 512;
static Frame ring[RING];
static uint32_t ringHead = 0, ringTail = 0;   // guarded by ringMux
static portMUX_TYPE ringMux = portMUX_INITIALIZER_UNLOCKED;

static void pushFrame(const Frame& f) {
  portENTER_CRITICAL(&ringMux);
  ring[ringHead % RING] = f;
  ringHead++;
  if (ringHead - ringTail > RING) ringTail = ringHead - RING;   // drop oldest if the network stalls
  portEXIT_CRITICAL(&ringMux);
}

static void netTask(void*) {
  HTTPClient http;
  String url = String(RELAY_URL) + "/sonar/" + DEVICE_ID + "/frames";
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(STREAM_BATCH_MS));
    if (WiFi.status() != WL_CONNECTED) continue;
    String body = "{\"samples\":[";
    int n = 0;
    while (n < 120) {
      Frame f;
      portENTER_CRITICAL(&ringMux);
      bool have = ringTail != ringHead;
      if (have) f = ring[ringTail++ % RING];
      portEXIT_CRITICAL(&ringMux);
      if (!have) break;
      char buf[120];
      snprintf(buf, sizeof buf, "%s[%lu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.1f,%.1f]", n ? "," : "",
               (unsigned long)f.t, f.a[0] / 1000.0f, f.a[1] / 1000.0f, f.a[2] / 1000.0f,
               f.g[0] / 100.0f, f.g[1] / 100.0f, f.g[2] / 100.0f,
               f.r[0] < 0 ? -1.0f : f.r[0] / 10.0f, f.r[1] < 0 ? -1.0f : f.r[1] / 10.0f);
      body += buf;
      n++;
    }
    if (!n) continue;
    body += "]}";
    http.setReuse(true);
    http.setTimeout(3000);
    if (!http.begin(url)) continue;
    http.addHeader("Content-Type", "application/json");
    int code = http.POST(body);
    if (code == 200) {
      JsonDocument r;
      if (!deserializeJson(r, http.getString()) && !r["warn"].isNull()) tripWarning(r["warn"]["label"].as<String>());
    }
    http.end();
  }
}

static void streamSample(uint32_t now, float ax, float ay, float az, float gx, float gy, float gz) {
  Frame f{now, {(int16_t)(ax * 1000), (int16_t)(ay * 1000), (int16_t)(az * 1000)},
          {(int16_t)constrain(gx * 100, -32767, 32767), (int16_t)constrain(gy * 100, -32767, 32767),
           (int16_t)constrain(gz * 100, -32767, 32767)}, {sonarMm[0], sonarMm[1]}};
  sonarMm[0] = sonarMm[1] = -1;
  if (WiFi.status() == WL_CONNECTED) pushFrame(f);
  else if (bridgeUp())
    Serial.printf("F %lu %d %d %d %d %d %d %d %d\n", (unsigned long)f.t, f.a[0], f.a[1], f.a[2],
                  f.g[0], f.g[1], f.g[2], f.r[0], f.r[1]);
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
  sonarBegin();
  Serial.printf("\nLifeline ESP32 %s | IMU %s | sonar #1 %s #2 %s | %s | relay %s\n", DEVICE_ID,
                imuOk ? "ok" : "NOT FOUND", sonars[0].present ? "ok" : "-", sonars[1].present ? "ok" : "-",
                shoeMode ? "EchoStep shoe mode" : "pendant mode", RELAY_URL);
  if (strcmp(WIFI_SSID, "your-wifi-or-hotspot") != 0) wifiEnsure();
  else Serial.println("[wifi] no secrets.h: waiting for the USB bridge (make bridge)");
  xTaskCreatePinnedToCore(netTask, "net", 8192, nullptr, 1, nullptr, 0);
  chime();
}

void loop() {
  static uint32_t lastSample = 0;
  uint32_t now = millis();
  if (strcmp(WIFI_SSID, "your-wifi-or-hotspot") != 0) wifiEnsure();
  serialPoll();
  handleButton();
  if (shoeMode) sonarTick(now);

  if (imuOk && now - lastSample >= IMU_PERIOD_MS) {
    lastSample = now;
    float ax, ay, az, gx, gy, gz;
    if (imuRead(ax, ay, az, gx, gy, gz)) {
      if (shoeMode) streamSample(now, ax, ay, az, gx, gy, gz);
      // Heel strikes look like falls, so the fall detector only runs when worn as a pendant.
      else if (detector.update(now / 1000.0f, ax, ay, az)) trigger("fall", detector.peakG());
    }
  }

  if (warnUntil && state == State::Idle) {       // trip warning: two short buzzes
    uint32_t e = now - warnStart;
    bool on = now < warnUntil && ((e < 160) || (e > 300 && e < 460));
    digitalWrite(PIN_BUZZER, on); digitalWrite(PIN_VIBE, on);
    if (now >= warnUntil) warnUntil = 0;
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

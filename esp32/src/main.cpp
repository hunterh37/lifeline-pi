// Lifeline ESP32 firmware. Same relay API as device/ (Pi).
//   Pendant:   IMU fall detection (BMI160 / MPU-6050), SOS hold, 15 s cancel countdown.
//   Room node: HC-SR04 floor zone that sees someone go down and stay down, even without the pendant.
//   Shoe:      HC-SR04 at the toe warns of obstacles ahead (vibration/buzzer); the IMU tracks strides
//              and watches for falls (walking interrupted, shoe tipped over and still).
//   Pendant + room node on one board (env esp32s3): the zone also grades the pendant's fall alerts.
// Feature flags come from platformio.ini (see include/features.h).
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>

#include "FallDetector.h"
#include "FloorZone.h"
#include "GaitTracker.h"
#include "ObstacleDetector.h"
#include "ShoeFallMonitor.h"
#include "features.h"
#include "imu.h"
#include "pins.h"
#include "sonar.h"

#if __has_include("secrets.h")
#include "secrets.h"
#define LIFELINE_ONLINE 1
#else
#warning "include/secrets.h missing: offline mode, alerts are printed to serial instead of sent"
#include "secrets.example.h"
#define LIFELINE_ONLINE 0
#endif

static const uint32_t COUNTDOWN_MS = 15000;
static const uint32_t HOLD_MS = 1000;
static const uint32_t HEARTBEAT_MS = 60000;
static const uint32_t ACK_POLL_MS = 3000;
static const uint32_t ACK_TIMEOUT_MS = 600000;
static const uint32_t IMU_PERIOD_MS = 10;     // 100 Hz: short impact spikes are missed at 50 Hz
static const float CONFIRM_WINDOW_S = 10;     // IMU fall within this of the zone's "went down" = high confidence

enum class State { Idle, Countdown, WaitingAck };
static State state = State::Idle;
struct Pending {
  String kind, source, confidence;
  float peak = 0;
};
static Pending pending;
static String alertId;
static uint32_t stateSince = 0, lastHeartbeat = 0, lastAckPoll = 0;
static bool streamRaw = false;

#if HAS_IMU
static bool imuOk = false;
#endif

#if FALL_DETECT
static FallConfig makeFallConfig() {
  FallConfig c;
  c.minTiltDeg = 45;   // must end up lying, not just sat down hard
  return c;
}
static FallDetector detector(makeFallConfig());
#endif

#if USES_SONAR
static float lastCm = -1;
static Preferences prefs;
#endif

#if HAS_SONAR
static FloorZone zone;
#endif

#if HAS_SHOE
static GaitTracker gait;
static ObstacleDetector obstacle;
static bool benchMode = false;        // trust every reading and warn even when not walking
static unsigned long obstacleAlerts = 0;
static ShoeFallMonitor shoeFall;
static unsigned long stridesAtAlert = 0;
#endif

static float sonarCm() {
#if USES_SONAR
  return lastCm;
#else
  return -1;
#endif
}

// ── Outputs ─────────────────────────────────────────────────────────────
static void led(uint8_t r, uint8_t g, uint8_t b) {
  static int32_t last = -1;               // only touch the LED when the colour changes
  int32_t c = (r << 16) | (g << 8) | b;
  if (c == last) return;
  last = c;
#if LED_IS_RGB
  neopixelWrite(PIN_LED, r, g, b);
#else
  // Single-colour LED: only the bright red/yellow states (alerts, obstacle pulses) light it,
  // so dim status colours (walking, calibrating) don't keep it on all the time.
  digitalWrite(PIN_LED, r > 16 ? HIGH : LOW);
#endif
}

static void signal(bool on) {
  led(on ? 64 : 0, 0, 0);
  digitalWrite(PIN_BUZZER, on);
  digitalWrite(PIN_VIBE, on);
}

static void chime() {
  for (int i = 0; i < 3; i++) {
    led(0, 40, 0); digitalWrite(PIN_BUZZER, HIGH); delay(80);
    led(0, 0, 0);  digitalWrite(PIN_BUZZER, LOW);  delay(80);
  }
}

static int batteryPct() {
  // 100k/100k divider: 4.2 V -> 2.1 V. Returns -1 if nothing is wired (reads ~0).
  uint32_t mv = analogReadMilliVolts(PIN_BATT_ADC) * 2;
  if (mv < 2500) return -1;
  return constrain(map(mv, 3300, 4200, 0, 100), 0, 100);
}

// ── Network ─────────────────────────────────────────────────────────────
static bool online() { return LIFELINE_ONLINE && WiFi.status() == WL_CONNECTED; }

static void wifiEnsure() {
#if LIFELINE_ONLINE
  if (WiFi.status() == WL_CONNECTED) return;
  static uint32_t lastTry = 0;
  if (lastTry && millis() - lastTry < 10000) return;
  lastTry = millis();
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
#endif
}

static int httpJson(const char* method, const String& path, const String& body, String& out) {
  if (!online()) return -1;
  HTTPClient http;
  http.setTimeout(5000);
  http.begin(String(RELAY_URL) + path);   // for https ngrok URLs this uses the default (insecure) client
  http.addHeader("Content-Type", "application/json");
  int code = strcmp(method, "GET") == 0 ? http.GET() : http.POST(body);
  if (code > 0) out = http.getString();
  http.end();
  return code;
}

static void addSensorFields(JsonDocument& doc) {
#if HAS_SONAR
  if (zone.calibrated()) doc["zone"] = zoneName(zone.zone());
#endif
#if HAS_SHOE
  doc["steps"] = gait.steps();
  if (gait.strideS() > 0) doc["stride_s"] = gait.strideS();
  doc["obstacle_alerts"] = obstacleAlerts;
#endif
}

static bool sendAlert() {
  JsonDocument doc;
  doc["device_id"] = DEVICE_ID;
  doc["kind"] = pending.kind;
  doc["source"] = pending.source;
  doc["confidence"] = pending.confidence;
  int b = batteryPct();
  if (b >= 0) doc["battery_pct"] = b;
  if (pending.peak > 0) doc["peak_g"] = pending.peak;
#if HAS_SONAR
  if (zone.calibrated()) doc["zone"] = zoneName(zone.zone());
#endif
  String body, resp;
  serializeJson(doc, body);

  if (!online()) {
    Serial.printf("[alert] OFFLINE, would POST /alerts %s\n", body.c_str());
    return false;
  }
  for (int attempt = 0; attempt < 4; attempt++) {
    int code = httpJson("POST", "/alerts", body, resp);
    if (code == 201 || code == 200) {
      JsonDocument r;
      if (!deserializeJson(r, resp)) alertId = r["id"].as<String>();
      Serial.printf("[alert] sent %s id=%s\n", body.c_str(), alertId.c_str());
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
  addSensorFields(doc);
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

// ── Alerts ──────────────────────────────────────────────────────────────
static void trigger(const char* kind, const char* source, const char* confidence, float peak = 0) {
  if (state != State::Idle) return;
  pending.kind = kind;
  pending.source = source;
  pending.confidence = confidence;
  pending.peak = peak;
  state = State::Countdown;
  stateSince = millis();
  Serial.printf("[alert] %s (%s, confidence %s): sending in %lus unless cancelled with the button\n",
                kind, source, confidence, (unsigned long)(COUNTDOWN_MS / 1000));
}

static void cancel(const char* why) {
  state = State::Idle;
  signal(false);
  Serial.printf("[alert] cancelled: %s\n", why);
}

static void handleButton() {
  static bool wasDown = false, holdFired = false;
  static uint32_t downAt = 0;
  bool down = digitalRead(PIN_BUTTON) == LOW;
  uint32_t now = millis();
  if (down && !wasDown) { downAt = now; holdFired = false; }
  if (down && !holdFired && now - downAt >= HOLD_MS && state == State::Idle) {
    holdFired = true;
    trigger("sos", "button", "high");
  }
  if (!down && wasDown && !holdFired && now - downAt > 30 && state == State::Countdown) cancel("by wearer");
  wasDown = down;
}

// ── Room sensor (HC-SR04 looking down) ──────────────────────────────────
#if HAS_SONAR
static void startCalibration() {
  zone.startCalibration();
  led(0, 0, 40);
  Serial.println("[zone] calibrating: keep the area under the sensor clear for ~3 s");
}

static void onZoneEvent(ZoneEvent ev) {
  switch (ev) {
    case ZoneEvent::Calibrated:
      prefs.putFloat("baseline", zone.baselineCm());
      led(0, 0, 0);
      Serial.printf("[zone] floor is %.0f cm away (saved; send 'c' to redo)\n", zone.baselineCm());
      break;
    case ZoneEvent::Changed:
      Serial.printf("[zone] -> %s (height %.0f cm)\n", zoneName(zone.zone()), zone.heightCm());
      break;
    case ZoneEvent::WentDown:
      Serial.printf("[zone] person went DOWN to floor level (height %.0f cm)\n", zone.heightCm());
      if (state == State::Countdown && pending.source == "imu" && pending.confidence != "high") {
        pending.confidence = "high";
        Serial.println("[fusion] room sensor confirms the pendant's fall: confidence high");
      }
      break;
    case ZoneEvent::OnFloorTooLong:
      Serial.printf("[zone] still on the floor after %.0f s\n", zone.config().onFloorAlertS);
      trigger("fall", "room_sensor", "medium");
      break;
    default:
      break;
  }
}
#endif

// ── Shoe (HC-SR04 looking forward) ──────────────────────────────────────
#if HAS_SHOE
static void startCalibration() {
  obstacle.startCalibration();
  led(0, 0, 40);
  Serial.println("[shoe] calibrating: stand still on open floor, nothing within 3 m ahead (~2 s)");
}

static void reportFloorEcho() {
  if (obstacle.floorEchoCm() > 0)
    Serial.printf("[shoe] WARNING: the beam hits the floor at %.0f cm, so nothing beyond that can be seen.\n"
                  "       Tilt the sensor up 10-15 deg and send 'c' again.\n", obstacle.floorEchoCm());
  else
    Serial.println("[shoe] beam is clear of the floor: good aim");
}

static void onSonarShoe(float t, float cm) {
  bool trusted = benchMode || gait.footFlat();
  if (obstacle.calibrating()) {
    if (trusted && obstacle.calibrate(cm)) {
      prefs.putFloat("floorEcho", obstacle.floorEchoCm());
      led(0, 0, 0);
      reportFloorEcho();
    }
    return;
  }
  Obstacle before = obstacle.level();
  Obstacle now = obstacle.update(t, cm, trusted);
  if (now != before) {
    bool active = benchMode || gait.walking(t);
    if (now != Obstacle::Clear && before == Obstacle::Clear && active) obstacleAlerts++;
    if (now == Obstacle::Clear) Serial.println("[shoe] path clear");
    else Serial.printf("[shoe] obstacle %s at %.0f cm%s\n", obstacleName(now), obstacle.distanceCm(),
                       active ? "" : " (standing still: not warning)");
  }
}

// Parking-sensor style feedback: pulses get faster as the obstacle gets closer. Only while walking.
static void shoeFeedback(uint32_t now, float t) {
  if (state != State::Idle || obstacle.calibrating()) return;   // alerts and calibration own the outputs
  bool active = benchMode || gait.walking(t);
  Obstacle lv = active ? obstacle.level() : Obstacle::Clear;
  uint32_t period = 0;
  if (lv == Obstacle::Danger) {
    period = 150;
  } else if (lv == Obstacle::Warn) {
    const ObstacleConfig& c = obstacle.config();
    float f = (obstacle.distanceCm() - c.dangerCm) / (c.warnCm - c.dangerCm);   // 0 near .. 1 far
    period = 200 + (uint32_t)(constrain(f, 0.0f, 1.0f) * 500);
  }
  bool on = period && (now % period) < 60;
  digitalWrite(PIN_VIBE, on);
  digitalWrite(PIN_BUZZER, on && lv == Obstacle::Danger);
  if (lv == Obstacle::Danger) led(on ? 64 : 8, 0, 0);
  else if (lv == Obstacle::Warn) led(on ? 48 : 6, on ? 24 : 3, 0);
  else led(0, active ? 4 : 0, 0);                                // dim green while walking
}

static void onShoeImu(float t, const ImuSample& s) {
  bool wasWatching = shoeFall.watching();
  ShoeFallResult r = shoeFall.update(t, s.ax, s.ay, s.az, s.gx, s.gy, s.gz, gait.footFlat(), gait.strides());
  if (shoeFall.watching() && !wasWatching)
    Serial.printf("[fall] walking interrupted, shoe tipped %.0f deg: watching for stillness\n", shoeFall.tiltDeg());
  if (!shoeFall.watching() && wasWatching && r == ShoeFallResult::None)
    Serial.println("[fall] shoe flat again: stood up, no alert");
  if (r == ShoeFallResult::None) return;
  stridesAtAlert = gait.strides();
  if (r == ShoeFallResult::Fall) {
    Serial.printf("[fall] FALL: jolt %.1f g, shoe tipped %.0f deg and still\n", shoeFall.peakG(), shoeFall.tiltDeg());
    trigger("fall", "shoe", "medium", shoeFall.peakG());
  } else {
    Serial.printf("[fall] POSSIBLE FALL: no jolt, but shoe tipped %.0f deg and still\n", shoeFall.tiltDeg());
    trigger("fall", "shoe", "low");
  }
}
#endif

// ── Pendant ─────────────────────────────────────────────────────────────
#if FALL_DETECT
// The zone never suppresses a pendant alert (its beam only covers one spot); it only grades it.
static const char* fallConfidence(float t) {
#if HAS_SONAR
  if (zone.calibrated()) {
    if (zone.recentlyWentDown(t, CONFIRM_WINDOW_S) || zone.zone() == Zone::Low) return "high";
    if (zone.zone() == Zone::Tall) return "low";   // someone is standing in the zone: dropped pendant?
  }
#endif
  return "medium";
}

static void onImuFall(float t) {
  const char* conf = fallConfidence(t);
  Serial.printf("[imu] fall: peak %.1f g, orientation change %.0f deg\n", detector.peakG(), detector.tiltDeg());
  trigger("fall", "imu", conf, detector.peakG());
}
#endif

// ── Serial console ──────────────────────────────────────────────────────
static void printHelp() {
  Serial.println("Commands: h help | s status | r raw CSV stream on/off | f simulate a fall"
#if USES_SONAR
                 " | c calibrate sonar"
#endif
#if HAS_SHOE
                 " | b bench mode on/off"
#endif
  );
}

static void printStatus() {
  Serial.printf("[status] state=%d wifi=%s battery=%d%%\n", (int)state,
                LIFELINE_ONLINE ? (online() ? "connected" : "connecting") : "offline", batteryPct());
#if HAS_IMU
  Serial.printf("[status] imu=%s at 0x%02X %s\n", imuName(), imuAddress(), imuOk ? "ok" : "NOT FOUND");
#endif
#if HAS_SONAR
  Serial.printf("[status] zone=%s floor=%.0f cm last=%.0f cm height=%.0f cm\n", zoneName(zone.zone()),
                zone.baselineCm(), lastCm, zone.heightCm());
#endif
#if HAS_SHOE
  Serial.printf("[status] shoe: obstacle=%s at %.0f cm, last reading %.0f cm, floor echo %.0f cm, bench=%s\n",
                obstacleName(obstacle.level()), obstacle.distanceCm(), lastCm, obstacle.floorEchoCm(),
                benchMode ? "on" : "off");
  Serial.printf("[status] gait: %s, foot %s, %lu steps, stride %.2f s, %lu obstacle warnings\n",
                gait.walking(millis() / 1000.0f) ? "walking" : "still", gait.footFlat() ? "flat" : "moving",
                gait.steps(), gait.strideS(), obstacleAlerts);
  Serial.printf("[status] fall monitor: %s, shoe tilt %.0f deg%s\n",
                shoeFall.learned() ? "armed" : "walk a few steps to learn the flat pose", shoeFall.tiltDeg(),
                shoeFall.watching() ? ", WATCHING" : "");
#endif
}

static void handleSerial() {
  while (Serial.available()) {
    switch (Serial.read()) {
      case 'h': printHelp(); break;
      case 's': printStatus(); break;
      case 'r':
        streamRaw = !streamRaw;
        if (streamRaw) Serial.println(HAS_IMU ? "t_ms,ax,ay,az,gx,gy,gz,g,sonar_cm" : "t_ms,zone_cm,height_cm");
        break;
      case 'f': trigger("fall", "simulated", "medium", 3.0f); break;
#if USES_SONAR
      case 'c': startCalibration(); break;
#endif
#if HAS_SHOE
      case 'b':
        benchMode = !benchMode;
        Serial.printf("[shoe] bench mode %s\n", benchMode ? "ON: every reading trusted, warns without walking"
                                                          : "off: warns only while walking, foot flat");
        break;
#endif
      default: break;
    }
  }
}

// ── Main ────────────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) delay(10);   // native USB: give the monitor a moment

  pinMode(PIN_BUTTON, INPUT_PULLUP);
#if !LED_IS_RGB
  pinMode(PIN_LED, OUTPUT);
#endif
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_VIBE, OUTPUT);
  signal(false);

  Serial.printf("\nLifeline %s | relay %s\n", DEVICE_ID, LIFELINE_ONLINE ? RELAY_URL : "OFFLINE (no secrets.h)");
#if HAS_IMU
  imuOk = imuBegin();
  Serial.printf("[imu] %s %s\n", imuName(), imuOk ? "ok" : "NOT FOUND");
  if (!imuOk) imuScan(Serial);
#endif
#if USES_SONAR
  prefs.begin("lifeline", false);
#endif
#if HAS_SONAR
  sonarBegin(100);
  float saved = prefs.getFloat("baseline", -1);
  if (saved > 0) {
    zone.setBaseline(saved);
    Serial.printf("[zone] using saved floor distance %.0f cm (send 'c' to recalibrate)\n", saved);
  } else {
    startCalibration();
  }
#endif
#if HAS_SHOE
  sonarBegin(60);   // ~16 readings/s: walking pace needs fresh readings every stance
  obstacle.setFloorEcho(prefs.getFloat("floorEcho", -1));
  Serial.println("[shoe] obstacle warning on. Send 'b' for bench mode (test by hand without walking),"
                 " 'c' to check the sensor's aim on open floor");
  if (obstacle.floorEchoCm() > 0) reportFloorEcho();
#endif
  printHelp();
  wifiEnsure();
  chime();
}

void loop() {
  uint32_t now = millis();
  float t = now / 1000.0f;
  wifiEnsure();
  handleButton();
  handleSerial();

#if USES_SONAR
  float cm;
  if (sonarPoll(cm)) {
    lastCm = cm;
#if HAS_SONAR
    onZoneEvent(zone.update(t, cm));
    if (streamRaw && !HAS_IMU) Serial.printf("%lu,%.1f,%.1f\n", (unsigned long)now, cm, zone.heightCm());
#endif
#if HAS_SHOE
    onSonarShoe(t, cm);
#endif
  }
#endif

#if HAS_IMU
  static uint32_t lastSample = 0;
  if (imuOk && now - lastSample >= IMU_PERIOD_MS) {
    lastSample = now;
    ImuSample s;
    if (imuRead(s)) {
      if (streamRaw) {
        float g = sqrtf(s.ax * s.ax + s.ay * s.ay + s.az * s.az);
        Serial.printf("%lu,%.3f,%.3f,%.3f,%.1f,%.1f,%.1f,%.3f,%.1f\n", (unsigned long)now, s.ax, s.ay, s.az, s.gx,
                      s.gy, s.gz, g, sonarCm());
      }
#if HAS_SHOE
      if (gait.update(t, s.ax, s.ay, s.az, s.gx, s.gy, s.gz) && gait.strides() % 10 == 0)
        Serial.printf("[gait] %lu steps, stride %.2f s\n", gait.steps(), gait.strideS());
      onShoeImu(t, s);
#endif
#if FALL_DETECT
      if (detector.update(t, s.ax, s.ay, s.az)) onImuFall(t);
      else if (detector.takeRejected())
        Serial.printf("[imu] impact + stillness, but orientation only changed %.0f deg: ignored (sat down hard?)\n",
                      detector.tiltDeg());
#endif
    }
  }
#endif

#if HAS_SHOE
  shoeFeedback(now, t);
#endif

  switch (state) {
    case State::Idle:
      break;
    case State::Countdown:
      signal(((now - stateSince) / 250) % 2 == 0);
#if HAS_SONAR
      // A ceiling sensor can't be reached to press cancel: if the person is upright again, stand down.
      if (pending.source == "room_sensor" && zone.upright()) { cancel("room sensor sees the person upright"); break; }
#endif
#if HAS_SHOE
      // Two real strides after a shoe fall alert = they're up and walking.
      if (pending.source == "shoe" && gait.strides() >= stridesAtAlert + 2) { cancel("walking again"); break; }
#endif
      if (now - stateSince >= COUNTDOWN_MS) {
        signal(false);
        if (sendAlert()) { state = State::WaitingAck; stateSince = now; }
        else state = State::Idle;
      }
      break;
    case State::WaitingAck:
      if (now - lastAckPoll >= ACK_POLL_MS) {
        lastAckPoll = now;
        String st = alertStatus();
        if (st == "acknowledged" || st == "resolved") {
          Serial.println("[alert] caregiver acknowledged");
          chime();
          state = State::Idle;
        }
      }
      if (now - stateSince > ACK_TIMEOUT_MS) state = State::Idle;
      break;
  }

  if (online() && (lastHeartbeat == 0 || now - lastHeartbeat >= HEARTBEAT_MS)) {
    lastHeartbeat = now;
    heartbeat();
  }
}

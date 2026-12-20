#include "sonar.h"

#include <Arduino.h>

#include "pins.h"

static uint32_t pingPeriodMs = 100;           // HC-SR04 wants >= 60 ms between pings
static const uint32_t ECHO_TIMEOUT_MS = 50;   // no echo: the module drops ECHO after ~38 ms
static const float MAX_CM = 400;

static volatile uint32_t riseUs = 0, pulseUs = 0;
static volatile bool ready = false;

static void IRAM_ATTR onEcho() {
  uint32_t now = micros();
  if (digitalRead(PIN_SONAR_ECHO)) {
    riseUs = now;
  } else if (riseUs) {
    pulseUs = now - riseUs;
    riseUs = 0;
    ready = true;
  }
}

void sonarBegin(uint32_t periodMs) {
  pingPeriodMs = periodMs < 60 ? 60 : periodMs;
  pinMode(PIN_SONAR_TRIG, OUTPUT);
  digitalWrite(PIN_SONAR_TRIG, LOW);
  pinMode(PIN_SONAR_ECHO, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_SONAR_ECHO), onEcho, CHANGE);
}

bool sonarPoll(float& cm) {
  static uint32_t lastPing = 0;
  static bool waiting = false;
  uint32_t now = millis();

  if (waiting) {
    if (ready) {
      ready = false;
      waiting = false;
      cm = pulseUs / 58.0f;   // speed of sound, there and back
      if (cm > MAX_CM) cm = -1;
      return true;
    }
    if (now - lastPing > ECHO_TIMEOUT_MS) {
      waiting = false;
      riseUs = 0;
      cm = -1;
      return true;
    }
    return false;
  }

  if (now - lastPing >= pingPeriodMs) {
    ready = false;
    riseUs = 0;
    digitalWrite(PIN_SONAR_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(PIN_SONAR_TRIG, LOW);
    lastPing = now;
    waiting = true;
  }
  return false;
}

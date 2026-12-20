// Obstacle detector for a forward-looking distance sensor at the toe of a shoe (HC-SR04).
//
// - Only trusts readings taken while the foot is flat. Mid-swing the toe points at the floor or the sky.
// - Learns the "floor echo": if the beam's lower edge clips the floor at a fixed distance, that echo
//   is ignored. Calibrate standing on open floor with nothing ahead.
// - Debounces level changes, and drops back to Clear when no trusted reading has arrived for holdS.
// Header-only, no Arduino deps.
#pragma once
#include <math.h>

enum class Obstacle { Clear, Warn, Danger };

inline const char* obstacleName(Obstacle o) {
  switch (o) {
    case Obstacle::Warn: return "warn";
    case Obstacle::Danger: return "danger";
    default: return "clear";
  }
}

struct ObstacleConfig {
  float warnCm = 100;          // about one second ahead at a slow walk
  float dangerCm = 40;         // next step
  float minCm = 4, maxCm = 300;
  float floorMargin = 0.85f;   // readings >= floorEcho * this are the floor, not an obstacle
  float holdS = 1.2f;          // keep the level this long without a trusted reading
  int confirm = 2;             // consecutive readings needed to change level
};

class ObstacleDetector {
 public:
  static const int CAL_N = 20;

  explicit ObstacleDetector(ObstacleConfig c = ObstacleConfig()) : cfg(c) {}

  // cm = distance or -1 (no echo). trusted = foot flat (or bench mode).
  Obstacle update(float t, float cm, bool trusted) {
    if (level_ != Obstacle::Clear && lastTrustedAt >= 0 && t - lastTrustedAt > cfg.holdS) {
      level_ = Obstacle::Clear;
      candN = 0;
    }
    if (!trusted) return level_;
    lastTrustedAt = t;

    bool echo = cm >= cfg.minCm && cm <= cfg.maxCm && !isFloor(cm);
    distance_ = echo ? cm : -1;
    Obstacle o = !echo ? Obstacle::Clear : cm <= cfg.dangerCm ? Obstacle::Danger
                                     : cm <= cfg.warnCm   ? Obstacle::Warn
                                                          : Obstacle::Clear;
    if (o == level_) { candN = 0; return level_; }
    if (o == candidate) candN++;
    else { candidate = o; candN = 1; }
    if (candN >= cfg.confirm) { level_ = o; candN = 0; }
    return level_;
  }

  // Calibration: feed CAL_N trusted readings standing on open floor. Returns true when done.
  void startCalibration() { calN = 0; calibrating_ = true; }
  bool calibrating() const { return calibrating_; }
  bool calibrate(float cm) {
    cal[calN++] = cm;
    if (calN < CAL_N) return false;
    calibrating_ = false;
    // A floor echo shows up as the same distance most of the time.
    float v[CAL_N];
    int n = 0;
    for (int i = 0; i < CAL_N; i++)
      if (cal[i] >= cfg.minCm && cal[i] <= cfg.maxCm) v[n++] = cal[i];
    floorEcho = -1;
    if (n >= CAL_N * 6 / 10) {
      float m = median(v, n);
      int near = 0;
      for (int i = 0; i < n; i++) if (fabsf(v[i] - m) <= 0.1f * m) near++;
      if (near >= n * 8 / 10) floorEcho = m;
    }
    return true;
  }

  void setFloorEcho(float cm) { floorEcho = cm; }
  float floorEchoCm() const { return floorEcho; }   // -1 = the beam doesn't see the floor (ideal)
  Obstacle level() const { return level_; }
  float distanceCm() const { return distance_; }
  const ObstacleConfig& config() const { return cfg; }

 private:
  bool isFloor(float cm) const { return floorEcho > 0 && cm >= floorEcho * cfg.floorMargin; }

  static float median(float* v, int n) {
    for (int i = 1; i < n; i++) {
      float x = v[i];
      int j = i - 1;
      while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; }
      v[j + 1] = x;
    }
    return v[n / 2];
  }

  ObstacleConfig cfg;
  Obstacle level_ = Obstacle::Clear, candidate = Obstacle::Clear;
  int candN = 0;
  float lastTrustedAt = -1, distance_ = -1, floorEcho = -1;
  bool calibrating_ = false;
  float cal[CAL_N];
  int calN = 0;
};

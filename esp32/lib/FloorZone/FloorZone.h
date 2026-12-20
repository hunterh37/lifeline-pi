// Floor-zone monitor for a downward-looking distance sensor (HC-SR04 on the ceiling or high on a wall).
//
// It learns the distance to the empty floor (the "map" of its zone), then turns each reading into the
// height of whatever is under it:
//   EMPTY  floor visible            (height < emptyBandCm)
//   LOW    lying person / object    (height < lowMaxCm)
//   MID    sitting, kneeling        (height < midMaxCm)
//   TALL   standing person
// A person who goes from MID/TALL to LOW within a few seconds "went down". If they stay LOW for
// onFloorAlertS it reports OnFloorTooLong. Something that appears LOW without anyone upright first
// (a pet, a laundry basket) never alerts.
// Header-only, no Arduino deps, so it is unit-tested on the host.
#pragma once
#include <math.h>

enum class Zone { Unknown, Empty, Low, Mid, Tall };
enum class ZoneEvent { None, Calibrated, Changed, WentDown, OnFloorTooLong };

inline const char* zoneName(Zone z) {
  switch (z) {
    case Zone::Empty: return "empty";
    case Zone::Low: return "low";
    case Zone::Mid: return "mid";
    case Zone::Tall: return "tall";
    default: return "unknown";
  }
}

struct ZoneConfig {
  float emptyBandCm = 15;      // up to this above the floor still counts as floor
  float lowMaxCm = 60;         // lying person (on back or side) or an object on the floor
  float midMaxCm = 140;        // sitting, kneeling, bending over
  float wentDownWindowS = 5;   // upright -> low within this many seconds = went down
  float onFloorAlertS = 30;    // still low this long after going down = alert
  int debounce = 3;            // consecutive readings needed to accept a new zone
  float minCm = 3, maxCm = 400;  // HC-SR04 usable range
};

class FloorZone {
 public:
  static const int MEDIAN_N = 5;
  static const int CALIB_N = 30;

  explicit FloorZone(ZoneConfig c = ZoneConfig()) : cfg(c) {}

  void startCalibration() {
    calibN = 0; calibrating_ = true; baseline = -1;
    zone_ = Zone::Unknown; candN = 0; ringN = 0;
    lastUprightAt = wentDownAt = onFloorSince = -1; alerted = false;
  }
  void setBaseline(float cm) { baseline = cm; calibrating_ = false; }

  bool calibrating() const { return calibrating_; }
  bool calibrated() const { return baseline > 0; }
  float baselineCm() const { return baseline; }
  float filteredCm() const { return filtered; }
  float heightCm() const { return calibrated() && filtered > 0 ? baseline - filtered : NAN; }
  Zone zone() const { return zone_; }
  bool upright() const { return zone_ == Zone::Mid || zone_ == Zone::Tall; }
  bool recentlyWentDown(float t, float withinS) const { return wentDownAt >= 0 && t - wentDownAt <= withinS; }
  const ZoneConfig& config() const { return cfg; }

  // t in seconds, cm = measured distance (anything outside minCm..maxCm, e.g. -1 for no echo, is skipped).
  ZoneEvent update(float t, float cm) {
    if (!(cm >= cfg.minCm && cm <= cfg.maxCm)) return ZoneEvent::None;

    if (calibrating_) {
      calib[calibN++] = cm;
      if (calibN < CALIB_N) return ZoneEvent::None;
      baseline = median(calib, CALIB_N);
      calibrating_ = false;
      return ZoneEvent::Calibrated;
    }
    if (!calibrated()) return ZoneEvent::None;

    ring[ringI] = cm;
    ringI = (ringI + 1) % MEDIAN_N;
    if (ringN < MEDIAN_N) ringN++;
    filtered = median(ring, ringN);
    Zone z = classify(baseline - filtered);

    if (z != zone_) {
      if (z == candidate) candN++;
      else { candidate = z; candN = 1; }
      if (candN >= cfg.debounce) {
        Zone prev = zone_;
        zone_ = z;
        candN = 0;
        return enter(prev, t);
      }
    } else {
      candN = 0;
    }

    if (upright()) lastUprightAt = t;
    if (zone_ == Zone::Low && onFloorSince >= 0 && !alerted && t - onFloorSince >= cfg.onFloorAlertS) {
      alerted = true;
      return ZoneEvent::OnFloorTooLong;
    }
    return ZoneEvent::None;
  }

 private:
  Zone classify(float h) const {
    if (h < cfg.emptyBandCm) return Zone::Empty;
    if (h < cfg.lowMaxCm) return Zone::Low;
    if (h < cfg.midMaxCm) return Zone::Mid;
    return Zone::Tall;
  }

  ZoneEvent enter(Zone prev, float t) {
    if (prev == Zone::Mid || prev == Zone::Tall) lastUprightAt = t;
    if (zone_ == Zone::Low && lastUprightAt >= 0 && t - lastUprightAt <= cfg.wentDownWindowS) {
      wentDownAt = onFloorSince = t;
      alerted = false;
      return ZoneEvent::WentDown;
    }
    if (zone_ != Zone::Low) { onFloorSince = -1; alerted = false; }
    if (upright()) lastUprightAt = t;
    return ZoneEvent::Changed;
  }

  static float median(const float* v, int n) {
    float s[CALIB_N];
    for (int i = 0; i < n; i++) {           // insertion sort, n <= 30
      float x = v[i];
      int j = i - 1;
      while (j >= 0 && s[j] > x) { s[j + 1] = s[j]; j--; }
      s[j + 1] = x;
    }
    return s[n / 2];
  }

  ZoneConfig cfg;
  bool calibrating_ = false;
  float calib[CALIB_N];
  int calibN = 0;
  float baseline = -1, filtered = -1;
  float ring[MEDIAN_N];
  int ringI = 0, ringN = 0;
  Zone zone_ = Zone::Unknown, candidate = Zone::Unknown;
  int candN = 0;
  float lastUprightAt = -1, wentDownAt = -1, onFloorSince = -1;
  bool alerted = false;
};

// Three-phase fall detector (free-fall -> impact -> stillness), plus an optional orientation check.
// With minTiltDeg = 0 (the default) it is the same algorithm and defaults as
// device/lifeline/fall_detector.py. Header-only, no Arduino deps.
#pragma once
#include <math.h>

struct FallConfig {
  float freefallG = 0.4f;
  float impactG = 2.5f;
  float windowS = 1.0f;
  float stillnessS = 2.0f;
  float toleranceG = 0.25f;
  // > 0: also require the gravity direction after the fall to differ from the one before it
  // by at least this many degrees (upright -> lying). Filters out "sat down hard".
  float minTiltDeg = 0.0f;
  float tiltTauS = 0.5f;   // smoothing of the pre-fall gravity direction
};

class FallDetector {
 public:
  explicit FallDetector(FallConfig c = FallConfig()) : cfg(c) { reset(); }

  void reset() {
    freefallAt = -1; impactAt = -1; stillStart = -1; peak = 0;
  }

  // t in seconds, acceleration in g. Returns true once per detected fall; peakG() holds the impact.
  bool update(float t, float ax, float ay, float az) {
    float g = sqrtf(ax * ax + ay * ay + az * az);

    if (impactAt >= 0) {                       // phase 3: wait for stillness
      if (fabsf(g - 1.0f) > cfg.toleranceG) {
        if (t - impactAt > cfg.stillnessS * 2) reset();
        else stillStart = -1;
        return false;
      }
      if (stillStart < 0) { stillStart = t; sx = sy = sz = 0; }
      sx += ax; sy += ay; sz += az;            // average gravity direction while still
      if (t - stillStart >= cfg.stillnessS) {
        lastPeak = peak;
        lastTilt = angleDeg(px, py, pz, sx, sy, sz);
        reset();
        if (cfg.minTiltDeg > 0 && lastTilt < cfg.minTiltDeg) { rejected = true; return false; }
        return true;
      }
      return false;
    }
    if (g < cfg.freefallG) {                                      // phase 1
      if (freefallAt < 0) { px = fx; py = fy; pz = fz; }          // orientation just before the drop
      freefallAt = t;
      return false;
    }
    if (freefallAt >= 0) {                                        // phase 2
      if (t - freefallAt > cfg.windowS) freefallAt = -1;
      else if (g > cfg.impactG) { impactAt = t; peak = g; freefallAt = -1; }
    } else {
      smooth(t, ax, ay, az);
    }
    return false;
  }

  float peakG() const { return lastPeak; }
  float tiltDeg() const { return lastTilt; }   // orientation change of the last candidate fall
  // True once after a candidate fall was dropped because the orientation barely changed.
  bool takeRejected() { bool r = rejected; rejected = false; return r; }

 private:
  void smooth(float t, float ax, float ay, float az) {
    float dt = t - lastT;
    float a = (!haveF || dt < 0 || dt > 1) ? 1.0f : dt / (cfg.tiltTauS + dt);
    fx += a * (ax - fx); fy += a * (ay - fy); fz += a * (az - fz);
    haveF = true;
    lastT = t;
  }

  static float angleDeg(float ax, float ay, float az, float bx, float by, float bz) {
    float na = sqrtf(ax * ax + ay * ay + az * az), nb = sqrtf(bx * bx + by * by + bz * bz);
    if (na < 1e-6f || nb < 1e-6f) return 0;
    float c = (ax * bx + ay * by + az * bz) / (na * nb);
    if (c > 1) c = 1;
    if (c < -1) c = -1;
    return acosf(c) * 57.29578f;
  }

  FallConfig cfg;
  float freefallAt, impactAt, stillStart, peak, lastPeak = 0;
  float fx = 0, fy = 0, fz = 1, lastT = 0;   // smoothed gravity (pre-fall)
  bool haveF = false;
  float px = 0, py = 0, pz = 1;              // snapshot at free-fall start
  float sx = 0, sy = 0, sz = 0;              // sum while still after impact
  float lastTilt = 0;
  bool rejected = false;
};

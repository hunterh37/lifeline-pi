// Three-phase fall detector (free-fall -> impact -> stillness).
// Same algorithm and defaults as device/lifeline/fall_detector.py. Header-only, no Arduino deps.
#pragma once
#include <math.h>

struct FallConfig {
  float freefallG = 0.4f;
  float impactG = 2.5f;
  float windowS = 1.0f;
  float stillnessS = 2.0f;
  float toleranceG = 0.25f;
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
      if (stillStart < 0) stillStart = t;
      if (t - stillStart >= cfg.stillnessS) {
        lastPeak = peak;
        reset();
        return true;
      }
      return false;
    }
    if (g < cfg.freefallG) { freefallAt = t; return false; }   // phase 1
    if (freefallAt >= 0) {                                        // phase 2
      if (t - freefallAt > cfg.windowS) freefallAt = -1;
      else if (g > cfg.impactG) { impactAt = t; peak = g; freefallAt = -1; }
    }
    return false;
  }

  float peakG() const { return lastPeak; }

 private:
  FallConfig cfg;
  float freefallAt, impactAt, stillStart, peak, lastPeak = 0;
};

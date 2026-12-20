// Gait tracker for an IMU on the shoe.
// Each stride of that foot is: foot flat (stance) -> fast rotation (swing) -> heel strike -> flat again.
// It reports when the foot is flat (the sonar aims straight ahead then, so readings are trustworthy),
// whether the wearer is walking, and a smoothed stride time (a fall-risk trend: slower, more variable
// strides are an early warning sign).
// One stride of one foot = two steps. Header-only, no Arduino deps.
#pragma once
#include <math.h>

struct GaitConfig {
  float stillAccTolG = 0.2f;     // |g - 1| below this ...
  float stillGyroDps = 40;       // ... and rotation below this = foot not moving
  float stillMinS = 0.05f;       // for at least this long = foot flat
  float swingGyroDps = 120;      // foot rotating faster than this = swing phase
  float minSwingS = 0.15f;       // swing -> flat shorter than this is a twitch, longer than max is not a step
  float maxSwingS = 1.5f;
  float walkingTimeoutS = 2.5f;  // no stride for this long = standing still
};

class GaitTracker {
 public:
  explicit GaitTracker(GaitConfig c = GaitConfig()) : cfg(c) {}

  // t in seconds, acceleration in g, rotation in deg/s. Returns true at the end of each stride.
  bool update(float t, float ax, float ay, float az, float gx, float gy, float gz) {
    float g = sqrtf(ax * ax + ay * ay + az * az);
    float w = sqrtf(gx * gx + gy * gy + gz * gz);

    bool stillNow = fabsf(g - 1.0f) < cfg.stillAccTolG && w < cfg.stillGyroDps;
    if (!stillNow) stillSince = -1;
    else if (stillSince < 0) stillSince = t;
    flat_ = stillSince >= 0 && t - stillSince >= cfg.stillMinS;

    if (!inSwing && w > cfg.swingGyroDps) { inSwing = true; swingStart = t; }
    if (inSwing && flat_) {
      inSwing = false;
      float d = t - swingStart;
      if (d >= cfg.minSwingS && d <= cfg.maxSwingS) {
        if (lastStride >= 0 && t - lastStride < 3) {
          float s = t - lastStride;
          strideS_ = strideS_ < 0 ? s : 0.8f * strideS_ + 0.2f * s;
        }
        lastStride = t;
        strides_++;
        return true;
      }
    }
    return false;
  }

  bool footFlat() const { return flat_; }
  bool walking(float t) const { return inSwing || (lastStride >= 0 && t - lastStride < cfg.walkingTimeoutS); }
  unsigned long strides() const { return strides_; }
  unsigned long steps() const { return strides_ * 2; }
  float strideS() const { return strideS_; }   // -1 until two strides in a row

 private:
  GaitConfig cfg;
  float stillSince = -1, swingStart = -1, lastStride = -1, strideS_ = -1;
  bool flat_ = false, inSwing = false;
  unsigned long strides_ = 0;
};

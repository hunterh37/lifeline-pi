// Fall monitor for an IMU on the shoe.
//
// A pendant sees the torso go horizontal; a shoe can't. What a shoe CAN see:
//   1. The wearer was walking (strides in the last few seconds) ...
//   2. ... the shoe suddenly stops being flat: on its side or toe up, more than tiltDeg away from
//      the "flat" pose it learns during walking (people on the floor rarely have their soles flat) ...
//   3. ... often with a jolt (impact) ...
//   4. ... and then it stays tilted and nearly still, with no more strides.
// Jolt + tilted & still for confirmJoltS  -> Fall          (confidence medium)
// No jolt, tilted & still for confirmNoJoltS -> PossibleFall (confidence low: slid down, slumped)
// It is cancelled if the shoe goes flat again (they stood up). Sitting down keeps the sole flat, and
// crossing legs a while after walking doesn't count because the strides are not recent.
// Header-only, no Arduino deps.
#pragma once
#include <math.h>

enum class ShoeFallResult { None, Fall, PossibleFall };

struct ShoeFallConfig {
  float tiltDeg = 50;          // shoe this far from its walking pose = not standing on it
  float backFlatDeg = 30;      // back within this = standing again
  float recentWalkS = 4;       // the stride before last must be this recent (one "stride" can be a leg swing)
  float joltG = 2.5f;          // impact around the moment the shoe tips over
  float joltWindowS = 1.5f;
  float stillDps = 60;         // smoothed rotation below this = lying still (small movements allowed)
  float confirmJoltS = 4;      // tilted + still this long after a jolt = fall
  float confirmNoJoltS = 15;   // without a jolt = possible fall
  float refTauS = 2;           // smoothing of the learned flat pose
};

class ShoeFallMonitor {
 public:
  explicit ShoeFallMonitor(ShoeFallConfig c = ShoeFallConfig()) : cfg(c) {}

  // footFlat = foot not moving (GaitTracker::footFlat), strides = GaitTracker::strides().
  ShoeFallResult update(float t, float ax, float ay, float az, float gx, float gy, float gz, bool footFlat,
                        unsigned long strides) {
    float dt = haveT ? t - lastT : 0;
    if (dt < 0 || dt > 1) dt = 0;
    lastT = t;
    haveT = true;

    if (strides != lastStrides) {
      prevStrideAt = lastStrideAt;
      lastStrideAt = t;
      lastStrides = strides;
    }

    float g = sqrtf(ax * ax + ay * ay + az * az);
    float w = sqrtf(gx * gx + gy * gy + gz * gz);
    if (g > cfg.joltG) { lastJoltAt = t; if (g > joltPeak || t - joltPeakAt > cfg.joltWindowS * 2) { joltPeak = g; joltPeakAt = t; } }

    // Lightly smoothed gravity direction and rotation rate.
    float a = haveCur ? dt / (0.3f + dt) : 1.0f;
    cx += a * (ax - cx); cy += a * (ay - cy); cz += a * (az - cz);
    haveCur = true;
    float aw = dt / (1.0f + dt);
    wAvg += aw * (w - wAvg);

    // Learn the flat pose from stance phases while walking.
    if (footFlat && lastStrideAt >= 0 && t - lastStrideAt < 1.0f && (!haveRef || angleDeg(rx, ry, rz, cx, cy, cz) < 25)) {
      float ar = haveRef ? dt / (cfg.refTauS + dt) : 1.0f;
      rx += ar * (cx - rx); ry += ar * (cy - ry); rz += ar * (cz - rz);
      haveRef = true;
    }
    if (!haveRef) return ShoeFallResult::None;

    tilt_ = angleDeg(rx, ry, rz, cx, cy, cz);

    switch (state) {
      case State::Idle:
        if (tilt_ > cfg.tiltDeg && prevStrideAt >= 0 && t - prevStrideAt <= cfg.recentWalkS) {
          state = State::Candidate;
          candStart = t;
          stillStart = -1;
        }
        break;
      case State::Candidate: {
        if (tilt_ < cfg.backFlatDeg) { state = State::Idle; break; }   // stood up / was just kneeling
        if (wAvg < cfg.stillDps) { if (stillStart < 0) stillStart = t; }
        else stillStart = -1;
        bool jolt = lastJoltAt >= 0 && lastJoltAt >= candStart - cfg.joltWindowS &&
                    lastJoltAt <= candStart + cfg.joltWindowS;
        float need = jolt ? cfg.confirmJoltS : cfg.confirmNoJoltS;
        if (stillStart >= 0 && t - stillStart >= need) {
          state = State::Done;
          peak_ = jolt ? joltPeak : 0;
          return jolt ? ShoeFallResult::Fall : ShoeFallResult::PossibleFall;
        }
        break;
      }
      case State::Done:
        if (tilt_ < cfg.backFlatDeg) state = State::Idle;   // re-arm once the shoe is flat again
        break;
    }
    return ShoeFallResult::None;
  }

  bool learned() const { return haveRef; }        // has seen enough walking to know "flat"
  bool watching() const { return state == State::Candidate; }
  float tiltDeg() const { return tilt_; }
  float peakG() const { return peak_; }

 private:
  enum class State { Idle, Candidate, Done };

  static float angleDeg(float ax, float ay, float az, float bx, float by, float bz) {
    float na = sqrtf(ax * ax + ay * ay + az * az), nb = sqrtf(bx * bx + by * by + bz * bz);
    if (na < 1e-6f || nb < 1e-6f) return 0;
    float c = (ax * bx + ay * by + az * bz) / (na * nb);
    if (c > 1) c = 1;
    if (c < -1) c = -1;
    return acosf(c) * 57.29578f;
  }

  ShoeFallConfig cfg;
  State state = State::Idle;
  bool haveT = false, haveCur = false, haveRef = false;
  float lastT = 0;
  float cx = 0, cy = 0, cz = 1, wAvg = 0;
  float rx = 0, ry = 0, rz = 1;
  unsigned long lastStrides = 0;
  float lastStrideAt = -1, prevStrideAt = -1;
  float lastJoltAt = -1, joltPeak = 0, joltPeakAt = -1;
  float candStart = -1, stillStart = -1;
  float tilt_ = 0, peak_ = 0;
};

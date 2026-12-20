#include <unity.h>
#include "../../lib/Gait/GaitTracker.h"
#include "../../lib/Obstacle/ObstacleDetector.h"
#include "../../lib/ShoeFall/ShoeFallMonitor.h"

void setUp() {}
void tearDown() {}

// ── Gait ────────────────────────────────────────────────────────────────
// One stride at 100 Hz: 0.6 s foot flat, 0.4 s swing (rotating 250 deg/s, accelerating).
static int walk(GaitTracker& g, float& t, int strides) {
  int events = 0;
  for (int s = 0; s < strides; s++) {
    for (int i = 0; i < 60; i++, t += 0.01f) events += g.update(t, 0, 0, 1, 0, 0, 0);
    for (int i = 0; i < 40; i++, t += 0.01f) events += g.update(t, 0.3f, 0, 1.3f, 0, 250, 0);
  }
  return events;
}

static void stand(GaitTracker& g, float& t, float seconds) {
  int n = (int)(seconds * 100);
  for (int i = 0; i < n; i++, t += 0.01f) g.update(t, 0, 0, 1, 0, 0, 0);
}

void test_counts_strides_and_stride_time() {
  GaitTracker g;
  float t = 0;
  int events = walk(g, t, 10);
  stand(g, t, 0.2f);                 // last swing lands
  TEST_ASSERT_EQUAL(10, events + 1); // the 10th stride completes during stand()
  TEST_ASSERT_EQUAL(10, (int)g.strides());
  TEST_ASSERT_EQUAL(20, (int)g.steps());
  TEST_ASSERT_FLOAT_WITHIN(0.05f, 1.0f, g.strideS());
  TEST_ASSERT_TRUE(g.walking(t));
  TEST_ASSERT_TRUE(g.footFlat());
}

void test_stops_walking_after_timeout() {
  GaitTracker g;
  float t = 0;
  walk(g, t, 3);
  stand(g, t, 3.0f);
  TEST_ASSERT_FALSE(g.walking(t));
}

void test_foot_not_flat_mid_swing() {
  GaitTracker g;
  float t = 0;
  for (int i = 0; i < 20; i++, t += 0.01f) g.update(t, 0.3f, 0, 1.3f, 0, 250, 0);
  TEST_ASSERT_FALSE(g.footFlat());
}

// ── Obstacle ────────────────────────────────────────────────────────────
// Sonar readings at ~16 Hz.
static Obstacle feed(ObstacleDetector& o, float& t, float cm, int n, bool trusted = true) {
  Obstacle l = o.level();
  for (int i = 0; i < n; i++, t += 0.06f) l = o.update(t, cm, trusted);
  return l;
}

void test_levels_by_distance() {
  ObstacleDetector o;
  float t = 0;
  TEST_ASSERT_TRUE(feed(o, t, 200, 5) == Obstacle::Clear);
  TEST_ASSERT_TRUE(feed(o, t, 80, 1) == Obstacle::Clear);   // one reading is not enough
  TEST_ASSERT_TRUE(feed(o, t, 80, 1) == Obstacle::Warn);
  TEST_ASSERT_TRUE(feed(o, t, 30, 2) == Obstacle::Danger);
  TEST_ASSERT_TRUE(feed(o, t, -1, 2) == Obstacle::Clear);   // no echo = nothing ahead
}

void test_ignores_untrusted_readings() {
  ObstacleDetector o;
  float t = 0;
  feed(o, t, 200, 5);
  TEST_ASSERT_TRUE(feed(o, t, 20, 10, false) == Obstacle::Clear);   // mid-swing: toe points at the floor
}

void test_drops_to_clear_without_trusted_readings() {
  ObstacleDetector o;
  float t = 0;
  TEST_ASSERT_TRUE(feed(o, t, 30, 3) == Obstacle::Danger);
  TEST_ASSERT_TRUE(feed(o, t, 30, 30, false) == Obstacle::Clear);   // 1.8 s with no trusted reading
}

void test_floor_echo_is_ignored() {
  ObstacleDetector o;
  o.setFloorEcho(60);
  float t = 0;
  TEST_ASSERT_TRUE(feed(o, t, 58, 5) == Obstacle::Clear);    // that's the floor
  TEST_ASSERT_TRUE(feed(o, t, 30, 3) == Obstacle::Danger);   // something closer than the floor
}

void test_calibration_finds_floor_echo_or_none() {
  ObstacleDetector o;
  o.startCalibration();
  bool done = false;
  for (int i = 0; i < ObstacleDetector::CAL_N; i++) done = o.calibrate(i % 2 ? 61 : 59);
  TEST_ASSERT_TRUE(done);
  TEST_ASSERT_FLOAT_WITHIN(2, 60, o.floorEchoCm());

  o.startCalibration();
  for (int i = 0; i < ObstacleDetector::CAL_N; i++) o.calibrate(-1);   // beam clear of the floor
  TEST_ASSERT_TRUE(o.floorEchoCm() < 0);
}

// ── Shoe fall monitor ───────────────────────────────────────────────────
// Gait tracker and fall monitor fed together at 100 Hz, as in the firmware.
struct Shoe {
  GaitTracker gait;
  ShoeFallMonitor fall;
  float t = 0;
  int falls = 0, possible = 0;
  void sample(float ax, float ay, float az, float gx, float gy, float gz) {
    gait.update(t, ax, ay, az, gx, gy, gz);
    ShoeFallResult r = fall.update(t, ax, ay, az, gx, gy, gz, gait.footFlat(), gait.strides());
    if (r == ShoeFallResult::Fall) falls++;
    if (r == ShoeFallResult::PossibleFall) possible++;
    t += 0.01f;
  }
  void hold(float ax, float ay, float az, float gx, float seconds) {
    int n = (int)(seconds * 100);
    for (int i = 0; i < n; i++) sample(ax, ay, az, gx, 0, 0);
  }
  void walk(int strides) {
    for (int s = 0; s < strides; s++) {
      hold(0, 0, 1, 0, 0.6f);         // stance, sole flat
      hold(0.3f, 0, 1.3f, 250, 0.4f);  // swing
    }
  }
};

void test_trip_with_impact_is_a_fall() {
  Shoe s;
  s.walk(5);
  TEST_ASSERT_TRUE(s.fall.learned());
  s.hold(0.5f, 0, 0.8f, 300, 0.3f);   // foot whips round as they go down
  s.hold(2, 2, 2, 0, 0.01f);          // hits the floor
  s.hold(1, 0, 0, 0, 8);              // shoe on its side, lying still
  TEST_ASSERT_EQUAL(1, s.falls);
  TEST_ASSERT_EQUAL(0, s.possible);
  TEST_ASSERT_TRUE(s.fall.peakG() > 3);
}

void test_slow_slump_is_a_possible_fall() {
  Shoe s;
  s.walk(5);
  s.hold(0, 0.7f, 0.7f, 90, 0.8f);    // slides down, no impact
  s.hold(0, 1, 0, 0, 20);
  TEST_ASSERT_EQUAL(0, s.falls);
  TEST_ASSERT_EQUAL(1, s.possible);
}

void test_sitting_down_is_not_a_fall() {
  Shoe s;
  s.walk(5);
  s.hold(0, 0, 1, 0, 30);             // sole stays flat
  TEST_ASSERT_EQUAL(0, s.falls + s.possible);
}

void test_kneeling_then_walking_on_is_not_a_fall() {
  Shoe s;
  s.walk(5);
  s.hold(1, 0, 0, 0, 3);              // kneels to pick something up
  s.walk(3);
  s.hold(0, 0, 1, 0, 20);
  TEST_ASSERT_EQUAL(0, s.falls + s.possible);
}

void test_crossing_legs_later_is_not_a_fall() {
  Shoe s;
  s.walk(5);
  s.hold(0, 0, 1, 0, 5);              // sat down a while ago
  s.hold(1, 0, 0, 0, 30);             // foot resting on its side
  TEST_ASSERT_EQUAL(0, s.falls + s.possible);
}

void test_needs_walking_to_learn_flat() {
  Shoe s;
  s.hold(1, 0, 0, 0, 30);
  TEST_ASSERT_FALSE(s.fall.learned());
  TEST_ASSERT_EQUAL(0, s.falls + s.possible);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_trip_with_impact_is_a_fall);
  RUN_TEST(test_slow_slump_is_a_possible_fall);
  RUN_TEST(test_sitting_down_is_not_a_fall);
  RUN_TEST(test_kneeling_then_walking_on_is_not_a_fall);
  RUN_TEST(test_crossing_legs_later_is_not_a_fall);
  RUN_TEST(test_needs_walking_to_learn_flat);
  RUN_TEST(test_counts_strides_and_stride_time);
  RUN_TEST(test_stops_walking_after_timeout);
  RUN_TEST(test_foot_not_flat_mid_swing);
  RUN_TEST(test_levels_by_distance);
  RUN_TEST(test_ignores_untrusted_readings);
  RUN_TEST(test_drops_to_clear_without_trusted_readings);
  RUN_TEST(test_floor_echo_is_ignored);
  RUN_TEST(test_calibration_finds_floor_echo_or_none);
  return UNITY_END();
}

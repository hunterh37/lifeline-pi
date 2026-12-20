#include <unity.h>
#include "../../lib/FallDetector/FallDetector.h"

struct S { float x, y, z; int n; };

static int feed(FallDetector& d, const S* segs, int count, float hz = 50) {
  int events = 0, i = 0;
  for (int s = 0; s < count; s++)
    for (int k = 0; k < segs[s].n; k++, i++)
      if (d.update(i / hz, segs[s].x, segs[s].y, segs[s].z)) events++;
  return events;
}

void setUp() {}
void tearDown() {}

void test_detects_fall() {
  FallDetector d;
  S segs[] = {{0, 0, 1, 25}, {0, 0, 0.1f, 15}, {2, 2, 2, 2}, {0, 0, 1, 150}};
  TEST_ASSERT_EQUAL(1, feed(d, segs, 4));
  TEST_ASSERT_TRUE(d.peakG() > 3.0f);
}

void test_ignores_impact_without_freefall() {
  FallDetector d;
  S segs[] = {{0, 0, 1, 20}, {2, 2, 2, 1}, {0, 0, 1, 200}};
  TEST_ASSERT_EQUAL(0, feed(d, segs, 3));
}

void test_ignores_jump_then_walking() {
  FallDetector d;
  S segs[] = {{0, 0, 0.1f, 10}, {2, 2, 2, 1}, {0.6f, 0.3f, 1.3f, 200}};
  TEST_ASSERT_EQUAL(0, feed(d, segs, 3));
}

void test_tilt_check_rejects_upright_landing() {
  FallConfig c;
  c.minTiltDeg = 45;
  FallDetector d(c);
  S segs[] = {{0, 0, 1, 25}, {0, 0, 0.1f, 15}, {2, 2, 2, 2}, {0, 0, 1, 150}};
  TEST_ASSERT_EQUAL(0, feed(d, segs, 4));
  TEST_ASSERT_TRUE(d.takeRejected());
  TEST_ASSERT_FALSE(d.takeRejected());   // reported once
}

void test_tilt_check_accepts_upright_to_lying() {
  FallConfig c;
  c.minTiltDeg = 45;
  FallDetector d(c);
  S segs[] = {{0, 0, 1, 25}, {0, 0, 0.1f, 15}, {2, 2, 2, 2}, {1, 0, 0, 150}};
  TEST_ASSERT_EQUAL(1, feed(d, segs, 4));
  TEST_ASSERT_TRUE(d.tiltDeg() > 80);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_detects_fall);
  RUN_TEST(test_ignores_impact_without_freefall);
  RUN_TEST(test_ignores_jump_then_walking);
  RUN_TEST(test_tilt_check_rejects_upright_landing);
  RUN_TEST(test_tilt_check_accepts_upright_to_lying);
  return UNITY_END();
}

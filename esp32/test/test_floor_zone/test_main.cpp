#include <unity.h>
#include "../../lib/FloorZone/FloorZone.h"

struct Counts { int ev[5] = {0, 0, 0, 0, 0}; };

// Feed a constant distance at 10 Hz (the sonar's ping rate) for `seconds`.
static void feed(FloorZone& z, float& t, float cm, float seconds, Counts& c) {
  int n = (int)(seconds * 10 + 0.5f);
  for (int i = 0; i < n; i++) {
    c.ev[(int)z.update(t, cm)]++;
    t += 0.1f;
  }
}

void setUp() {}
void tearDown() {}

void test_calibrates_floor_distance() {
  FloorZone z;
  z.startCalibration();
  float t = 0;
  Counts c;
  feed(z, t, -1, 1, c);    // no-echo readings are ignored
  feed(z, t, 250, 3, c);
  TEST_ASSERT_EQUAL(1, c.ev[(int)ZoneEvent::Calibrated]);
  TEST_ASSERT_FLOAT_WITHIN(0.1f, 250, z.baselineCm());
}

void test_person_falls_and_stays_down() {
  FloorZone z;
  z.setBaseline(250);
  float t = 0;
  Counts c;
  feed(z, t, 250, 2, c);
  TEST_ASSERT_TRUE(z.zone() == Zone::Empty);
  feed(z, t, 90, 3, c);    // standing: 160 cm tall
  TEST_ASSERT_TRUE(z.zone() == Zone::Tall);
  feed(z, t, 220, 1, c);   // lying: 30 cm
  TEST_ASSERT_TRUE(z.zone() == Zone::Low);
  TEST_ASSERT_EQUAL(1, c.ev[(int)ZoneEvent::WentDown]);
  TEST_ASSERT_TRUE(z.recentlyWentDown(t, 5));
  feed(z, t, 220, 31, c);
  TEST_ASSERT_EQUAL(1, c.ev[(int)ZoneEvent::OnFloorTooLong]);
  feed(z, t, 220, 30, c);
  TEST_ASSERT_EQUAL(1, c.ev[(int)ZoneEvent::OnFloorTooLong]);   // once per episode
}

void test_person_gets_up_before_alert() {
  FloorZone z;
  z.setBaseline(250);
  float t = 0;
  Counts c;
  feed(z, t, 90, 3, c);
  feed(z, t, 220, 10, c);
  feed(z, t, 90, 3, c);    // back on their feet
  TEST_ASSERT_TRUE(z.upright());
  feed(z, t, 250, 30, c);
  TEST_ASSERT_EQUAL(0, c.ev[(int)ZoneEvent::OnFloorTooLong]);
}

void test_pet_or_object_never_alerts() {
  FloorZone z;
  z.setBaseline(250);
  float t = 0;
  Counts c;
  feed(z, t, 250, 2, c);
  feed(z, t, 215, 60, c);  // 35 cm high, but nobody was upright first
  TEST_ASSERT_TRUE(z.zone() == Zone::Low);
  TEST_ASSERT_EQUAL(0, c.ev[(int)ZoneEvent::WentDown]);
  TEST_ASSERT_EQUAL(0, c.ev[(int)ZoneEvent::OnFloorTooLong]);
}

void test_sitting_is_mid_not_low() {
  FloorZone z;
  z.setBaseline(250);
  float t = 0;
  Counts c;
  feed(z, t, 90, 3, c);
  feed(z, t, 130, 5, c);   // sitting: 120 cm
  TEST_ASSERT_TRUE(z.zone() == Zone::Mid);
  TEST_ASSERT_EQUAL(0, c.ev[(int)ZoneEvent::WentDown]);
}

void test_single_spikes_are_filtered() {
  FloorZone z;
  z.setBaseline(250);
  float t = 0;
  Counts c;
  feed(z, t, 250, 2, c);
  for (int i = 0; i < 20; i++) {   // one bad echo in every five
    c.ev[(int)z.update(t, i % 5 == 0 ? 100 : 250)]++;
    t += 0.1f;
  }
  TEST_ASSERT_TRUE(z.zone() == Zone::Empty);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_calibrates_floor_distance);
  RUN_TEST(test_person_falls_and_stays_down);
  RUN_TEST(test_person_gets_up_before_alert);
  RUN_TEST(test_pet_or_object_never_alerts);
  RUN_TEST(test_sitting_is_mid_not_low);
  RUN_TEST(test_single_spikes_are_filtered);
  return UNITY_END();
}

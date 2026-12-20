#include <unity.h>
#include <vector>
#include "../../lib/Bmi160Fifo/Bmi160Fifo.h"

using bmi160::parseFifo;

struct Got { int16_t g[3], a[3]; };

static std::vector<Got> run(const std::vector<uint8_t>& b, bmi160::FifoResult& r) {
  std::vector<Got> out;
  r = parseFifo(b.data(), b.size(), [&](const int16_t g[3], const int16_t a[3]) {
    out.push_back({{g[0], g[1], g[2]}, {a[0], a[1], a[2]}});
  });
  return out;
}

void setUp() {}
void tearDown() {}

void test_gyro_accel_frame_little_endian_gyro_first() {
  // gx=1 gy=-1 gz=0x1234 | ax=2048 (1 g at +/-16 g) ay=-2048 az=0
  std::vector<uint8_t> b = {0x8C, 0x01, 0x00, 0xFF, 0xFF, 0x34, 0x12, 0x00, 0x08, 0x00, 0xF8, 0x00, 0x00};
  bmi160::FifoResult r;
  auto f = run(b, r);
  TEST_ASSERT_EQUAL(1, (int)f.size());
  TEST_ASSERT_EQUAL(1, f[0].g[0]); TEST_ASSERT_EQUAL(-1, f[0].g[1]); TEST_ASSERT_EQUAL(0x1234, f[0].g[2]);
  TEST_ASSERT_EQUAL(2048, f[0].a[0]); TEST_ASSERT_EQUAL(-2048, f[0].a[1]); TEST_ASSERT_EQUAL(0, f[0].a[2]);
  TEST_ASSERT_FALSE(r.corrupt);
}

void test_skip_config_time_frames_and_overread() {
  std::vector<uint8_t> b = {0x48, 0x00,                       // input config change
                            0x40, 0x05,                       // 5 frames lost
                            0x8C, 0,0,0,0,0,0, 0,0,0,0,0,0,
                            0x44, 0x10, 0x20, 0x30,           // sensortime
                            0x8C, 0,0,0,0,0,0, 0,0,0,0,0,0,
                            0x80, 0x00, 0x80};                // FIFO empty
  bmi160::FifoResult r;
  auto f = run(b, r);
  TEST_ASSERT_EQUAL(2, (int)f.size());
  TEST_ASSERT_EQUAL(5, (int)r.skipped);
  TEST_ASSERT_FALSE(r.corrupt);
}

void test_truncated_or_unknown_is_corrupt() {
  bmi160::FifoResult r;
  run({0x8C, 1, 2, 3}, r);
  TEST_ASSERT_TRUE(r.corrupt);
  auto f = run({0x8C, 0,0,0,0,0,0, 0,0,0,0,0,0, 0x13, 0x00}, r);
  TEST_ASSERT_EQUAL(1, (int)f.size());
  TEST_ASSERT_TRUE(r.corrupt);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_gyro_accel_frame_little_endian_gyro_first);
  RUN_TEST(test_skip_config_time_frames_and_overread);
  RUN_TEST(test_truncated_or_unknown_is_corrupt);
  return UNITY_END();
}

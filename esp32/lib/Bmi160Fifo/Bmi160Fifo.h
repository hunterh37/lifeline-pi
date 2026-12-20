// BMI160 FIFO (header mode) parser. Header-only, no Arduino deps, unit-tested natively.
// Frame layout from Bosch's BMI160 datasheet / BMI160_driver (bmi160_defs.h):
//   0x8C  gyro + accel: gx gy gz ax ay az, int16 little-endian (12 bytes)
//   0x84  accel only (6)   0x88 gyro only (6)
//   0x40  skip frame: 1 byte = number of frames lost to FIFO overflow
//   0x44  sensortime: 3 bytes        0x48  input-config change: 1 byte
//   0x80  over-read (FIFO empty): stop
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace bmi160 {

enum : uint8_t {
  HEAD_G_A = 0x8C, HEAD_A = 0x84, HEAD_G = 0x88, HEAD_SKIP = 0x40,
  HEAD_TIME = 0x44, HEAD_CONFIG = 0x48, HEAD_OVERREAD = 0x80,
};

struct FifoResult {
  size_t frames = 0;     // complete gyro+accel frames delivered
  size_t skipped = 0;    // frames the sensor reported as lost (FIFO overflow)
  bool corrupt = false;  // unknown header or truncated frame: caller should flush the FIFO
};

inline int16_t le16(const uint8_t* p) { return (int16_t)(uint16_t)(p[0] | (p[1] << 8)); }

// Calls onFrame(const int16_t g[3], const int16_t a[3]) for each gyro+accel frame, in order.
template <typename F>
FifoResult parseFifo(const uint8_t* buf, size_t len, F onFrame) {
  FifoResult r;
  size_t i = 0;
  while (i < len) {
    uint8_t h = buf[i++];
    size_t need = 0;
    switch (h) {
      case HEAD_G_A: need = 12; break;
      case HEAD_A: case HEAD_G: need = 6; break;
      case HEAD_SKIP: case HEAD_CONFIG: need = 1; break;
      case HEAD_TIME: need = 3; break;
      case HEAD_OVERREAD: return r;
      default: r.corrupt = true; return r;
    }
    if (i + need > len) { r.corrupt = true; return r; }
    if (h == HEAD_G_A) {
      int16_t g[3] = {le16(buf + i), le16(buf + i + 2), le16(buf + i + 4)};
      int16_t a[3] = {le16(buf + i + 6), le16(buf + i + 8), le16(buf + i + 10)};
      onFrame(g, a);
      r.frames++;
    } else if (h == HEAD_SKIP) {
      r.skipped += buf[i];
    }
    i += need;
  }
  return r;
}

}  // namespace bmi160

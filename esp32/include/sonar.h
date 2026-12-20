// HC-SR04 driver. Non-blocking: the echo is timed by an interrupt, so the 100 Hz IMU loop keeps running.
#pragma once
#include <stdint.h>

// periodMs: time between pings. 60 ms is the HC-SR04 minimum (echoes from the last ping must die out).
void sonarBegin(uint32_t periodMs = 100);
// Call every loop. Returns true when a reading is ready:
// cm = distance, or -1 when there was no echo (nothing in range, or a soft surface absorbed it).
bool sonarPoll(float& cm);

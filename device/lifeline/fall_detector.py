"""Three-phase fall detector: free-fall -> impact -> stillness.

Feed it accelerometer samples (in g) with timestamps; it returns a FallEvent
once a full pattern is seen. Pure Python so it is unit-testable off-device.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass


@dataclass
class FallEvent:
    at: float
    peak_g: float


class FallDetector:
    def __init__(self, freefall_g=0.4, impact_g=2.5, window_s=1.0,
                 stillness_s=2.0, stillness_tolerance_g=0.25):
        self.freefall_g = freefall_g
        self.impact_g = impact_g
        self.window_s = window_s
        self.stillness_s = stillness_s
        self.tol = stillness_tolerance_g
        self.reset()

    def reset(self):
        self._freefall_at: float | None = None
        self._impact_at: float | None = None
        self._peak = 0.0
        self._still = deque()

    @staticmethod
    def magnitude(ax: float, ay: float, az: float) -> float:
        return math.sqrt(ax * ax + ay * ay + az * az)

    def update(self, t: float, ax: float, ay: float, az: float) -> FallEvent | None:
        g = self.magnitude(ax, ay, az)

        # Phase 3: waiting for stillness after impact
        if self._impact_at is not None:
            if abs(g - 1.0) > self.tol:
                # moving again; if it's been a while, person is probably fine
                if t - self._impact_at > self.stillness_s * 2:
                    self.reset()
                else:
                    self._still.clear()
                return None
            self._still.append(t)
            if self._still[-1] - self._still[0] >= self.stillness_s:
                ev = FallEvent(at=self._impact_at, peak_g=round(self._peak, 2))
                self.reset()
                return ev
            return None

        # Phase 1: free-fall
        if g < self.freefall_g:
            self._freefall_at = t
            return None

        # Phase 2: impact within window after free-fall
        if self._freefall_at is not None:
            if t - self._freefall_at > self.window_s:
                self._freefall_at = None
            elif g > self.impact_g:
                self._impact_at = t
                self._peak = g
                self._freefall_at = None
        return None

"""Synthetic 100 Hz IMU stream for testing the relay + Research Studio without a board.

Speaks the same POST /stream/{id}/frames protocol as the ESP32 (batches of ~20 samples every
200 ms). The signal is SYNTHETIC: standing / walking-like oscillation with sensor noise, and a
scripted fall (free-fall dip, impact spike, lying still) every --fall-every seconds. It exists to
exercise plumbing and QC, not to train or validate any fall detector.

    server/.venv/bin/python server/sim_stream.py --server http://localhost:8000 --device sim-pendant
    # add --loss 0.05 --jitter-ms 3 to see the Studio's QC panel react
"""
from __future__ import annotations

import argparse
import math
import random
import time

import httpx


def synth(t: float, fall_every: float, rng: random.Random) -> list[float]:
    """Accel (g) and gyro (deg/s) at time t, sensor axes with z up when upright."""
    phase = t % fall_every
    n = lambda s: rng.gauss(0, s)                       # noqa: E731
    walking = (phase // 10) % 2 == 1 and phase < fall_every - 8
    if fall_every - 8 <= phase < fall_every - 7.6:      # 0.4 s free fall
        return [n(.05), n(.05), 0.15 + n(.05), n(20), 250 + n(30), n(20)]
    if fall_every - 7.6 <= phase < fall_every - 7.5:    # impact
        return [3.5 + n(1), 1.5 + n(.5), 5 + n(1.5), n(200), -400 + n(100), n(200)]
    if fall_every - 7.5 <= phase:                       # lying on the side, still
        return [0.98 + n(.01), n(.01), 0.1 + n(.01), n(.5), n(.5), n(.5)]
    if walking:
        w = 2 * math.pi * 1.8 * t
        return [0.15 * math.sin(w) + n(.03), 0.08 * math.sin(w / 2) + n(.03),
                1 + 0.25 * math.sin(w) ** 2 + n(.03), 30 * math.sin(w / 2) + n(2), 15 * math.cos(w) + n(2), n(2)]
    return [n(.01), n(.01), 1 + n(.01), n(.5), n(.5), n(.5)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--device", default="sim-pendant")
    ap.add_argument("--token", default=None)
    ap.add_argument("--hz", type=float, default=100.0)
    ap.add_argument("--fall-every", type=float, default=30.0)
    ap.add_argument("--loss", type=float, default=0.0, help="fraction of batches dropped in transit")
    ap.add_argument("--jitter-ms", type=float, default=0.3, help="std of sample timing jitter")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = forever)")
    ap.add_argument("--accel-scale", type=float, default=1.0,
                    help="multiply acceleration by this (8 imitates a sensor left at +-2 g under a +-16 g scale)")
    a = ap.parse_args()

    rng = random.Random(1)
    http = httpx.Client(base_url=a.server, timeout=5, headers={"X-Stream-Token": a.token} if a.token else {})
    boot = random.SystemRandom().getrandbits(32)   # NOT from the seeded rng: a restarted simulator must look like a reboot
    idx, start = 0, time.monotonic()
    next_t = start
    batch: list[list[float]] = []
    sent = lost = 0
    print(f"[sim] {a.device} -> {a.server}  (synthetic data)")
    while not a.seconds or time.monotonic() - start < a.seconds:
        next_t += 1.0 / a.hz
        time.sleep(max(0.0, next_t - time.monotonic()))
        t = next_t - start
        t_us = int((t + rng.gauss(0, a.jitter_ms / 1000)) * 1e6)
        v = synth(t, a.fall_every, rng)
        v[:3] = [max(-16.0, min(16.0, x * a.accel_scale)) for x in v[:3]]   # a real sensor saturates at full scale
        batch.append([idx, t_us, *[round(x, 4) for x in v]])
        idx += 1
        if len(batch) >= int(a.hz / 5):
            if rng.random() < a.loss:
                lost += len(batch)
            else:
                try:
                    http.post(f"/stream/{a.device}/frames", json={
                        "imu": "simulated", "accel_range_g": 16, "gyro_range_dps": 2000,
                        "boot": boot, "samples": batch}).raise_for_status()
                    sent += len(batch)
                except httpx.HTTPError as e:
                    print(f"[sim] relay error: {e}")
            batch = []
            if idx % int(a.hz * 10) == 0:
                print(f"[sim] t={t:6.1f}s sent={sent} dropped_in_transit={lost}")


if __name__ == "__main__":
    main()

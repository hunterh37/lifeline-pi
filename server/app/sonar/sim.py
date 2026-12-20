"""Synthetic EchoStep walk: a shoe with an IMU + 2 HC-SR04s doing laps of a living room.

Produces the exact rows the ESP32 streams ([t_ms, ax, ay, az, gx, gy, gz, r1_cm, r2_cm]), so the
whole mapping pipeline (and the iOS 3D view) can be demoed and tested without hardware.
Run standalone to feed a relay:  python -m app.sonar.sim --server http://localhost:8000
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .geom import G, add, qconj, qfrom_euler, qmul, qrot, qto_rotvec, scale, sub
from .mapper import DEG, MOUNT, Mount

Box = tuple[tuple[float, float, float], tuple[float, float, float]]

# Room 5 x 4 m, walls 2.4 m. World frame matches the mapper once the start pose is (1.0, 0.8) facing +x.
ROOM = (5.0, 4.0, 2.4)
OBSTACLES: dict[str, Box] = {
    "table_top": ((2.0, 1.45, 0.70), (3.0, 2.25, 0.75)),
    "leg1": ((2.03, 1.48, 0.0), (2.08, 1.53, 0.70)),
    "leg2": ((2.92, 1.48, 0.0), (2.97, 1.53, 0.70)),
    "leg3": ((2.03, 2.17, 0.0), (2.08, 2.22, 0.70)),
    "leg4": ((2.92, 2.17, 0.0), (2.97, 2.22, 0.70)),
    "sofa": ((0.3, 3.15, 0.0), (2.4, 3.95, 0.85)),
    "shelf": ((4.6, 0.15, 0.0), (4.95, 1.3, 1.8)),
    "rug": ((2.1, 0.35, 0.0), (3.1, 1.25, 0.03)),    # thick rug: 3 cm edge
    "box": ((3.85, 2.45, 0.0), (4.2, 2.75, 0.22)),     # a parcel left in the lane
}
# Appears only after the baseline laps: shows the "New object" rule (a laundry basket left by the lane).
LATE: dict[str, Box] = {"basket": ((3.35, 0.88, 0.0), (3.65, 1.18, 0.28))}
START = (1.0, 0.8)
LAP = [(1.0, 0.8), (4.0, 0.8), (4.0, 1.85), (3.4, 2.7), (1.0, 2.7), (1.0, 0.8)]


def _ray_box(o, d, box: Box) -> float | None:
    lo, hi = box
    tmin, tmax = -math.inf, math.inf
    for i in range(3):
        if abs(d[i]) < 1e-12:
            if o[i] < lo[i] or o[i] > hi[i]:
                return None
            continue
        t1, t2 = (lo[i] - o[i]) / d[i], (hi[i] - o[i]) / d[i]
        tmin, tmax = max(tmin, min(t1, t2)), min(tmax, max(t1, t2))
    if tmax < max(tmin, 0):
        return None
    return tmin if tmin > 0 else None


def _box_normal(p, box: Box):
    lo, hi = box
    best, n = 1e9, (0, 0, 1)
    for i in range(3):
        for s, v in ((-1, lo[i]), (1, hi[i])):
            if abs(p[i] - v) < best:
                best = abs(p[i] - v)
                n = tuple(s if j == i else 0 for j in range(3))
    return n


def raycast(o, d, max_r=4.0, grazing_deg=72.0, late: bool = False) -> float | None:
    """First echo along d: walls, floor and obstacles. Grazing hits do not echo back (like a real HC-SR04)."""
    best, normal = None, None
    W, D, H = ROOM
    planes = [((0, 0, 1), 0.0, 2), ((1, 0, 0), 0.0, 0), ((-1, 0, 0), W, 0), ((0, 1, 0), 0.0, 1), ((0, -1, 0), D, 1)]
    for n, v, axis in planes:
        if abs(d[axis]) < 1e-9:
            continue
        t = (v - o[axis]) / d[axis]
        if t > 0 and (best is None or t < best):
            best, normal = t, n
    for box in [*OBSTACLES.values(), *(LATE.values() if late else ())]:
        t = _ray_box(o, d, box)
        if t is not None and (best is None or t < best):
            best, normal = t, _box_normal(add(o, scale(d, t)), box)
    if best is None or best > max_r:
        return None
    cosi = abs(sum(normal[i] * d[i] for i in range(3)))
    if cosi < math.cos(grazing_deg * DEG):
        return None
    return best


def floor_height(x, y) -> float:
    lo, hi = OBSTACLES["rug"]
    return hi[2] if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] else 0.0


@dataclass
class Footfall:
    x: float
    y: float
    yaw: float


def footfalls(laps: int = 3, stride: float = 1.0) -> list[Footfall]:
    pts: list[Footfall] = []
    route = [START] + LAP[1:] * 1
    route = [START] + [p for _ in range(laps) for p in LAP[1:]]
    for (ax, ay), (bx, by) in zip(route, route[1:]):
        seg = math.hypot(bx - ax, by - ay)
        n = max(1, round(seg / stride))
        yaw = math.atan2(by - ay, bx - ax)
        if not pts:
            pts.append(Footfall(ax, ay, 0.0))
        for i in range(1, n + 1):
            pts.append(Footfall(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, yaw))
    return pts


class Walk:
    """Continuous foot pose: stance (flat, still) then swing (lift, toe-down -> toe-up pitch sweep, turn)."""
    STANCE, SWING, LEAD = 0.55, 0.6, 2.0

    CATCH = 0.45    # stumble: the toe catches at 45 % of the swing and the foot slams down short

    def __init__(self, laps: int = 3, mount: Mount = MOUNT, stumble: bool = False):
        self.falls = footfalls(laps)
        self.per_lap = (len(self.falls) - 1) // max(laps, 1)
        self.stumble = stumble
        if stumble:     # one more stride straight ahead, cut short by a trip
            a, b = self.falls[-2], self.falls[-1]
            self.falls.append(Footfall(2 * b.x - a.x, 2 * b.y - a.y, b.yaw))
        self.mount = mount
        self.cycle = self.STANCE + self.SWING
        self.duration = self.LEAD + self.cycle * (len(self.falls) - 1) + 1.0

    def lap_end(self, lap: int) -> float:
        return self.LEAD + self.cycle * self.per_lap * lap + self.STANCE

    def pose(self, t: float):
        h = self.mount.imu_height
        if t < self.LEAD:
            f = self.falls[0]
            return (f.x, f.y, floor_height(f.x, f.y) + h), qfrom_euler(f.yaw, 0.0)
        k, rem = divmod(t - self.LEAD, self.cycle)
        k = int(k)
        if k >= len(self.falls) - 1:
            if self.stumble:     # stays where the trip left it
                return self.pose(self.LEAD + self.cycle * (len(self.falls) - 1) - 1e-6)
            f = self.falls[-1]
            return (f.x, f.y, floor_height(f.x, f.y) + h), qfrom_euler(f.yaw, 0.0)
        a, b = self.falls[k], self.falls[k + 1]
        if rem < self.STANCE:
            return (a.x, a.y, floor_height(a.x, a.y) + h), qfrom_euler(a.yaw, 0.0)
        tau = (rem - self.STANCE) / self.SWING
        za, zb = floor_height(a.x, a.y) + h, floor_height(b.x, b.y) + h
        dyaw = (b.yaw - a.yaw + math.pi) % (2 * math.pi) - math.pi
        if self.stumble and k == len(self.falls) - 2 and tau > self.CATCH:
            # caught: forward motion stops dead, the foot drops to the floor where it is
            c = self.CATCH
            # forward speed at the catch, bled off over ~30 ms (a hard but finite jolt, ~5-8 g)
            v = math.pi / 2 * math.sin(math.pi * c) / self.SWING
            td = 0.03
            s = (1 - math.cos(math.pi * c)) / 2 + v * td * (1 - math.exp(-(tau - c) * self.SWING / td))
            u = min(1.0, (tau - c) / 0.25)
            pitch = -42 * DEG * math.sin(2 * math.pi * c) * math.sin(math.pi * c) ** 0.5 * (1 - u)
            pos = (a.x + (b.x - a.x) * s, a.y + (b.y - a.y) * s, za + 0.09 * math.sin(math.pi * c) ** 2 * (1 - u))
            return pos, qfrom_euler(a.yaw + dyaw * s, pitch)
        s = (1 - math.cos(math.pi * tau)) / 2
        pitch = -42 * DEG * math.sin(2 * math.pi * tau) * math.sin(math.pi * tau) ** 0.5
        pos = (a.x + (b.x - a.x) * s, a.y + (b.y - a.y) * s, za + (zb - za) * s + 0.09 * math.sin(math.pi * tau) ** 2)
        return pos, qfrom_euler(a.yaw + dyaw * s, pitch)


def generate(laps: int = 3, rate_hz: int = 100, seed: int = 7, noise: bool = True, mount: Mount = MOUNT,
             new_object_after: float | None = None, stumble: bool = False):
    """Yield device rows for the whole walk. new_object_after: seconds after which LATE objects exist.
    stumble: end the walk with a trip (short, jolted stride) and the shoe lying still."""
    rng = random.Random(seed)
    walk = Walk(laps, mount, stumble)
    dt = 1.0 / rate_hz
    hd = 0.002
    bias = (0.4, -0.3, 0.25) if noise else (0, 0, 0)
    n = int(walk.duration * rate_hz)
    ping_every = max(1, int(0.05 * rate_hz))           # each sensor at 20 Hz, staggered
    for i in range(n):
        t = i * dt
        p0, q0 = walk.pose(t - hd)
        p1, q1 = walk.pose(t)
        p2, q2 = walk.pose(t + hd)
        acc_w = scale(add(sub(p2, p1), sub(p0, p1)), 1 / hd ** 2)
        f_body = qrot(qconj(q1), (acc_w[0], acc_w[1], acc_w[2] + G))
        acc = tuple(max(-16.0, min(16.0, v)) for v in scale(f_body, 1 / G))   # +-16 g sensor range
        w = scale(qto_rotvec(qmul(qconj(q0), q2)), 1 / (2 * hd))
        gyro = tuple(w[j] / DEG + bias[j] for j in range(3))
        if noise:
            acc = tuple(a + rng.gauss(0, 0.006) for a in acc)
            gyro = tuple(g + rng.gauss(0, 0.15) for g in gyro)
        rs = [-1.0, -1.0]
        for s in range(min(2, len(mount.sonars))):
            if (i + s * ping_every // 2) % ping_every == 0:
                off, u = mount.beam(s)
                origin = add(p1, qrot(q1, off))
                d = qrot(q1, u)
                # HC-SR04 reports the nearest echo inside its cone
                best = None
                cone = mount.echo_cone_deg * DEG
                for da, db in ((0, 0), (cone, 0), (-cone, 0), (0, cone), (0, -cone)):
                    qd = qfrom_euler(da, db)
                    dd = qrot(q1, qrot(qd, u))
                    r = raycast(origin, dd, late=new_object_after is not None and t >= new_object_after)
                    if r is not None and (best is None or r < best):
                        best = r
                if best is None:
                    rs[s] = 0.0
                else:
                    rs[s] = round(max(2.0, best * 100 + (rng.gauss(0, 0.6) if noise else 0)), 1)
        yield [round(t * 1000), *(round(a, 4) for a in acc), *(round(g, 3) for g in gyro), *rs]


def main():
    import argparse
    import time

    import httpx

    ap = argparse.ArgumentParser(description="Stream a simulated EchoStep walk to a relay")
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--device", default="echostep-sim")
    ap.add_argument("--laps", type=int, default=3)
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    batch: list = []
    with httpx.Client(timeout=5) as c:
        for row in generate(a.laps):
            batch.append(row)
            if len(batch) == 10:
                r = c.post(f"{a.server}/sonar/{a.device}/frames", json={"samples": batch}).json()
                if r.get("warn"):
                    print("BUZZ:", r["warn"]["label"])
                batch = []
                time.sleep(0.1 / a.speed)


if __name__ == "__main__":
    main()

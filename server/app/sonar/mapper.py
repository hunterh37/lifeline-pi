"""EchoStep sonar mapping: foot-mounted IMU dead reckoning + HC-SR04 echoes -> 3D voxel map + hazards.

Pipeline (docs/Lifeline-EchoStep-Shoe-Concept.pdf, page 3):
  IMU 100 Hz -> orientation (gyro + Mahony gravity correction) -> step detection + ZUPT
  -> position (double integration between foot-flats, drift removed per stride)
  -> sonar range r projected as p = x + R(o + r*u) -> 5 cm log-odds voxels -> hazard rules.

Frames: world x = initial forward, y = left, z = up, origin = shoe start on the floor.
Body frame of the IMU (heel pod): x toward the toe, y left, z up when the shoe is flat.
Sample rows from the device: [t_ms, ax_g, ay_g, az_g, gx_dps, gy_dps, gz_dps, r1_cm, r2_cm]
  r = -1: no ping this sample; r = 0: ping with no echo (unknown, not free); else range in cm.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone

from .gait import Stride, is_stumble, metrics as gait_metrics
from .geom import (G, Quat, Vec, add, cross, norm, qconj, qfrom_rotvec, qmul, qnormalize,
                   qrot, scale, sub, yaw_pitch)

DEG = math.pi / 180


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


# ── Mount geometry ──────────────────────────────────────────────────────
@dataclass(frozen=True)
class Sonar:
    offset: Vec           # sensor position in the IMU body frame (m)
    yaw_deg: float        # beam yaw relative to the toe (+ = left)
    down_deg: float = 15  # beam tilted down


@dataclass(frozen=True)
class Mount:
    imu_height: float = 0.03                       # IMU above the sole when flat
    sonars: tuple[Sonar, ...] = (Sonar((0.25, 0.0, 0.02), 0.0),      # #1 toe, 15 deg down
                                 Sonar((0.22, 0.04, 0.02), 45.0))    # #2 side, 45 deg left (optional)
    cone_deg: float = 15                           # HC-SR04 half-angle used for the occupancy arc
    echo_cone_deg: float = 7.5                     # effective half-angle of the strongest first echo

    def beam(self, i: int) -> tuple[Vec, Vec]:
        s = self.sonars[i]
        y, d = s.yaw_deg * DEG, s.down_deg * DEG
        return s.offset, (math.cos(d) * math.cos(y), math.cos(d) * math.sin(y), -math.sin(d))


MOUNT = Mount()


# ── Foot inertial navigation with zero-velocity updates ────────────────
@dataclass
class _Sample:
    t: float
    x: Vec
    q: Quat


class ShoeNav:
    STILL_ACC = 0.12        # | |a| - 1 g | below this (g)
    STILL_GYRO = 0.9        # |w| below this (rad/s)
    STILL_N = 4             # consecutive still samples = foot-flat
    KP = 2.0                # Mahony gravity correction gain
    INIT_N = 30             # still samples used to initialise attitude + gyro bias

    def __init__(self, mount: Mount = MOUNT):
        self.mount = mount
        self.q: Quat = (1.0, 0.0, 0.0, 0.0)
        self.v: Vec = (0.0, 0.0, 0.0)
        self.x: Vec = (0.0, 0.0, mount.imu_height)
        self.bias: Vec = (0.0, 0.0, 0.0)
        self.t: float | None = None
        self.ready = False
        self._init: list[tuple[Vec, Vec]] = []
        self._still = 0
        self.stance = True
        self.swing: list[_Sample] = []
        self.swing_t0 = 0.0
        self.stance_z = mount.imu_height
        self.steps = 0
        self.distance = 0.0
        self.last_step_xy = (0.0, 0.0)
        self.last_step_t = 0.0
        self.step_points: list[Vec] = []
        self.strides: list[Stride] = []          # gait: one per counted foot-flat (device time)
        self.last_flat_t: float | None = None    # device time of the last counted foot-flat
        self._swing_acc: list[tuple[float, float]] = []   # (t, |a| g) during the current swing
        self.last_stumble_wall: float | None = None
        self.steps_at_stumble = 0

    # attitude from a still accelerometer reading, yaw = 0
    def _level(self, a: Vec) -> Quat:
        up = scale(a, 1 / (norm(a) or 1))           # gravity reaction = world up, in body frame
        axis = cross(up, (0.0, 0.0, 1.0))
        ang = math.acos(max(-1.0, min(1.0, up[2])))
        return qnormalize(qfrom_rotvec(scale(axis, ang / (norm(axis) or 1)))) if norm(axis) > 1e-9 else (1.0, 0, 0, 0)

    def update(self, t: float, acc_g: Vec, gyro_dps: Vec) -> str:
        """Advance one IMU sample. Returns 'init', 'stance', 'swing' or 'step' (stance just began)."""
        w_raw = scale(gyro_dps, DEG)
        if not self.ready:
            self._init.append((acc_g, w_raw))
            if len(self._init) > self.INIT_N:
                self._init.pop(0)
            still = all(abs(norm(a) - 1) < self.STILL_ACC and norm(w) < self.STILL_GYRO for a, w in self._init)
            if len(self._init) == self.INIT_N and still:
                n = len(self._init)
                a = scale(tuple(sum(s[0][i] for s in self._init) for i in range(3)), 1 / n)
                self.bias = scale(tuple(sum(s[1][i] for s in self._init) for i in range(3)), 1 / n)
                self.q = self._level(a)
                self.ready, self.t = True, t
            return "init"

        dt = t - (self.t if self.t is not None else t)
        self.t = t
        if dt <= 0 or dt > 0.5:          # duplicate or long gap: keep attitude, kill velocity
            self.v = (0.0, 0.0, 0.0)
            dt = 0.0 if dt <= 0 else 0.01

        w = sub(w_raw, self.bias)
        an = norm(acc_g)
        still_now = abs(an - 1) < self.STILL_ACC and norm(w) < self.STILL_GYRO
        # Mahony: pull estimated "up" toward the measured specific force when it is ~1 g
        if abs(an - 1) < 0.15:
            up_est = qrot(qconj(self.q), (0.0, 0.0, 1.0))
            err = cross(scale(acc_g, 1 / an), up_est)
            w = add(w, scale(err, self.KP * (3.0 if still_now else 1.0)))
        self.q = qnormalize(qmul(self.q, qfrom_rotvec(scale(w, dt))))

        self._still = self._still + 1 if still_now else 0
        if self._still >= self.STILL_N:
            if not self.stance:
                self._end_swing()
                self.stance = True
                return "step"
            self.v = (0.0, 0.0, 0.0)
            self.bias = add(scale(self.bias, 0.995), scale(w_raw, 0.005))   # track gyro bias while flat
            return "stance"

        if self.stance:                 # toe-off
            self.stance = False
            self.swing = [_Sample(t - dt, self.x, self.q)]
            self.swing_t0 = t - dt
            self._swing_acc = []
        self._swing_acc.append((t, an))
        f_world = qrot(self.q, scale(acc_g, G))
        a_lin = (f_world[0], f_world[1], f_world[2] - G)
        self.v = add(self.v, scale(a_lin, dt))
        self.x = add(self.x, scale(self.v, dt))
        self.swing.append(_Sample(t, self.x, self.q))
        return "swing"

    def _end_swing(self):
        """ZUPT: velocity should be 0 at foot-flat. Remove the linear velocity drift over the stride."""
        if not self.swing:
            return
        t0, t1 = self.swing_t0, self.swing[-1].t
        T = max(t1 - t0, 1e-3)
        verr = self.v
        corrected = []
        for s in self.swing:
            k = (s.t - t0) ** 2 / (2 * T)
            corrected.append(_Sample(s.t, sub(s.x, scale(verr, k)), s.q))
        end = corrected[-1].x
        # floors are flat: small height changes between foot-flats are drift, not stairs
        dz = end[2] - self.stance_z
        if abs(dz) < 0.05:
            corrected = [_Sample(s.t, (s.x[0], s.x[1], s.x[2] - dz * (s.t - t0) / T), s.q) for s in corrected]
        else:
            self.stance_z = end[2]
        self.swing = corrected
        self.x = corrected[-1].x
        self.v = (0.0, 0.0, 0.0)
        step = math.hypot(self.x[0] - self.last_step_xy[0], self.x[1] - self.last_step_xy[1])
        if step > 0.15:
            self.steps += 1
            self.distance += step
            self.last_step_xy = (self.x[0], self.x[1])
            self.step_points.append(self.x)
            self.last_step_t = time.time()
            mid = [a for (ts, a) in self._swing_acc if 0.2 <= (ts - t0) / T <= 0.7]
            peak = max(mid, default=1.0)
            if self.last_flat_t is not None:
                dur = t1 - self.last_flat_t
                trip = is_stumble(step, dur, peak, self.strides)
                self.strides.append(Stride(t1, step, dur, peak, trip))
                if len(self.strides) > 400:
                    del self.strides[:100]
                if trip:
                    self.last_stumble_wall = time.time()
                    self.steps_at_stumble = self.steps
            self.last_flat_t = t1

    def pose_at(self, t: float) -> tuple[Vec, Quat]:
        """Corrected pose for a time inside the last swing (or current pose)."""
        for s in reversed(self.swing):
            if s.t <= t + 1e-6:
                return s.x, s.q
        return self.x, self.q


# ── Voxel map ───────────────────────────────────────────────────────────
RES = 0.05
FLOOR_RES = 0.15
L_HIT, L_ARC, L_MISS = 0.9, 0.35, -0.3
L_MIN, L_MAX, L_OCC = -2.0, 3.5, 0.6
MAX_RANGE = 4.0


def vkey(p: Vec) -> tuple[int, int, int]:
    return (math.floor(p[0] / RES), math.floor(p[1] / RES), math.floor(p[2] / RES))


def vcenter(k: tuple[int, int, int]) -> Vec:
    return ((k[0] + 0.5) * RES, (k[1] + 0.5) * RES, (k[2] + 0.5) * RES)


def height_class(z: float) -> int:
    if z < 0.05:
        return 0      # floor
    if z < 0.35:
        return 1      # rug / low obstacle
    if z < 1.3:
        return 2      # furniture
    return 3          # wall


@dataclass
class Hazard:
    id: str
    kind: str
    x: float
    y: float
    z: float
    size_m: float
    label: str
    is_new: bool = False

    def as_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


class VoxelMap:
    def __init__(self):
        self.lo: dict[tuple[int, int, int], float] = {}
        self.floor: dict[tuple[int, int], list[float]] = {}   # [sum_z, n]
        self.baseline: set[tuple[int, int, int]] | None = None
        self.pings = 0
        self.version = 0

    def _bump(self, k, d):
        self.lo[k] = max(L_MIN, min(L_MAX, self.lo.get(k, 0.0) + d))

    def integrate(self, origin: Vec, direction: Vec, r: float, mount: Mount = MOUNT, side: Vec | None = None) -> bool:
        """One echo: free cone before r, occupied arc at r. Returns False if the echo was unusable.

        An HC-SR04 reports the FIRST echo anywhere in its ~15 deg half-angle cone, so the centre ray
        is only a guess. If the centre point would be under the floor, the echo must have come from
        the upper part of the cone, so we tilt the guess up until it is above the floor.
        """
        side = side or (0.0, 0.0, 1.0)
        perp = cross(side, direction)
        pn = norm(perp)
        perp = scale(perp, 1 / pn) if pn > 1e-6 else (0.0, 1.0, 0.0)
        upv = cross(direction, perp)                       # "up" across the beam
        cone = mount.cone_deg * DEG
        d = direction
        for tilt in (0.0, 0.33, 0.66, 1.0):
            a = tilt * cone
            d = direction if tilt == 0 else add(scale(direction, math.cos(a)), scale(upv, math.sin(a)))
            if origin[2] + d[2] * r >= -0.06:
                break
        else:
            return False
        self.pings += 1
        self.version += 1
        hit = add(origin, scale(d, r))
        hit_k = vkey(hit)
        seen = set()
        for i in range(1, int((r - RES) / RES)):           # free space up to one cell before the echo
            k = vkey(add(origin, scale(d, i * RES)))
            if k != hit_k and k not in seen:
                seen.add(k)
                self._bump(k, L_MISS)
        for frac, w in ((0.0, L_HIT), (0.5, L_ARC), (-0.5, L_ARC), (1.0, L_ARC * 0.6), (-1.0, L_ARC * 0.6)):
            a = frac * cone
            dd = add(scale(d, math.cos(a)), scale(perp, math.sin(a)))
            p = add(origin, scale(dd, r))
            if p[2] >= -0.06:
                self._bump(vkey(p), w)
        # fine floor-height grid (rug edges, drops): only short, steep pings with a small footprint
        elev = math.asin(max(-1.0, min(1.0, direction[2])))
        # On a flat floor the first echo comes from the steepest ray in the cone, not the centre.
        if d is direction and elev < -15 * DEG and r < 1.5 and hit[2] < 0.08:
            a = mount.echo_cone_deg * DEG
            steep = add(scale(direction, math.cos(a)), scale(upv, -math.sin(a)))
            fp = add(origin, scale(steep, r))
            fk = (math.floor(fp[0] / FLOOR_RES), math.floor(fp[1] / FLOOR_RES))
            cell = self.floor.setdefault(fk, [0.0, 0])
            cell[0] += fp[2]
            cell[1] += 1
        return True

    def occupied(self) -> dict[tuple[int, int, int], float]:
        return {k: v for k, v in self.lo.items() if v > L_OCC}

    def points(self, limit: int = 40000) -> list[list[float]]:
        occ = self.occupied()
        items = sorted(occ.items(), key=lambda kv: -kv[1])[:limit]
        out = []
        for k, v in items:
            c = vcenter(k)
            out.append([round(c[0], 3), round(c[1], 3), round(c[2], 3), height_class(c[2]),
                        round(min(1.0, (v - L_OCC) / (L_MAX - L_OCC) + 0.2), 2)])
        return out

    def bounds(self):
        occ = self.occupied()
        if not occ:
            return None
        lo = [min(k[i] for k in occ) * RES for i in range(3)]
        hi = [(max(k[i] for k in occ) + 1) * RES for i in range(3)]
        return {"min": [round(v, 2) for v in lo], "max": [round(v, 2) for v in hi]}

    # ── hazard rules (concept doc page 4) ──
    def hazards(self, footprints: list[Vec] | None = None) -> list[Hazard]:
        """footprints: where the foot actually stood. Nothing can be on the floor there, and echoes
        within a stride of the foot are mostly the other foot / leg, so low returns there are ignored."""
        occ = self.occupied()
        feet = [(f[0], f[1]) for f in (footprints or [])]
        tall_cols: set[tuple[int, int]] = {(k[0], k[1]) for k in occ if k[2] >= 8}   # >= 40 cm
        out: list[Hazard] = []

        # Clutter / New: returns 5-35 cm high in open floor (not the foot of a wall or furniture)
        low = {(k[0], k[1]): k for k, v in occ.items() if 1 <= k[2] <= 6 and v >= 1.0}
        cand = {c for c in low if not any((c[0] + dx, c[1] + dy) in tall_cols
                                          for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
        for cl in _clusters_r(cand, 2):
            if len(cl) < 2:
                continue
            ks = [k for c in cl for k in occ if (k[0], k[1]) == c and 1 <= k[2] <= 6 and occ[k] >= 1.0]
            if len(ks) < 3 or max(k[2] for k in ks) < 2:      # need >= 3 solid returns reaching 10 cm+
                continue
            xs = [(c[0] + 0.5) * RES for c in cl]
            ys = [(c[1] + 0.5) * RES for c in cl]
            top = (max(k[2] for k in ks) + 1) * RES
            size = max(max(xs) - min(xs), max(ys) - min(ys)) + RES
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            if any(math.hypot(cx - fx, cy - fy) < 0.3 for fx, fy in feet):
                continue
            is_new = False
            if self.baseline is not None:
                known = sum(1 for k in ks if any((k[0] + dx, k[1] + dy, k[2]) in self.baseline
                                                 for dx in (-1, 0, 1) for dy in (-1, 0, 1)))
                is_new = known < 0.3 * len(ks)
            kind = "new" if is_new else "clutter"
            label = (f"New object since baseline, {top * 100:.0f} cm tall" if is_new
                     else f"Low obstacle, {top * 100:.0f} cm tall")
            out.append(Hazard(f"{kind}-{round(cx * 10)}-{round(cy * 10)}", kind, cx, cy, top / 2, size, label, is_new))

        # Edge / Drop from the fine floor-height grid
        fl = {k: v[0] / v[1] for k, v in self.floor.items() if v[1] >= 3}
        # compare each floor cell with the median floor around it (sparse grid, so not just neighbours)
        edge_cells, drop_cells = {}, {}
        for (i, j), z in fl.items():
            around = sorted(nz for (a, b), nz in fl.items()
                            if (a, b) != (i, j) and abs(a - i) <= 4 and abs(b - j) <= 4)
            if len(around) < 3:
                continue
            dz = z - around[len(around) // 2]
            if 0.02 <= dz <= 0.05:
                edge_cells[(i, j)] = dz
            elif dz < -0.08:
                drop_cells[(i, j)] = -dz
        for kind, cells in (("edge", edge_cells), ("drop", drop_cells)):
            for cl in _clusters_r(set(cells), 2):
                if kind == "edge" and len(cl) < 4:
                    continue
                xs = [(c[0] + 0.5) * FLOOR_RES for c in cl]
                ys = [(c[1] + 0.5) * FLOOR_RES for c in cl]
                h = max(cells[c] for c in cl)
                cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
                if any(math.hypot(cx - fx, cy - fy) < 0.3 for fx, fy in feet):
                    continue
                size = max(max(xs) - min(xs), max(ys) - min(ys)) + FLOOR_RES
                label = (f"Rug edge or threshold, {h * 100:.0f} cm" if kind == "edge"
                         else f"Step down, {h * 100:.0f} cm")
                out.append(Hazard(f"{kind}-{round(cx * 10)}-{round(cy * 10)}", kind, cx, cy,
                                  fl[max(cl, key=lambda c: fl[c])], size, label))
        return out

    def to_json(self) -> dict:
        return {"lo": [[*k, round(v, 3)] for k, v in self.lo.items()],
                "floor": [[*k, round(v[0], 4), v[1]] for k, v in self.floor.items()],
                "baseline": [list(k) for k in self.baseline] if self.baseline is not None else None,
                "pings": self.pings}

    @classmethod
    def from_json(cls, d: dict) -> "VoxelMap":
        m = cls()
        m.lo = {(int(a), int(b), int(c)): float(v) for a, b, c, v in d.get("lo", [])}
        m.floor = {(int(a), int(b)): [float(s), int(n)] for a, b, s, n in d.get("floor", [])}
        if d.get("baseline") is not None:
            m.baseline = {tuple(k) for k in d["baseline"]}
        m.pings = d.get("pings", 0)
        return m


def _clusters_r(cells: set[tuple[int, int]], radius: int) -> list[list[tuple[int, int]]]:
    """Clusters where members may be up to `radius` cells apart (for the sparse floor grid)."""
    left, out = set(cells), []
    while left:
        seed = left.pop()
        group, queue = [seed], deque([seed])
        while queue:
            c = queue.popleft()
            near = [n for n in left if abs(n[0] - c[0]) <= radius and abs(n[1] - c[1]) <= radius]
            for n in near:
                left.discard(n)
                group.append(n)
                queue.append(n)
        out.append(group)
    return out


def _clusters(cells: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    left, out = set(cells), []
    while left:
        seed = left.pop()
        group, queue = [seed], deque([seed])
        while queue:
            c = queue.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (c[0] + dx, c[1] + dy)
                    if n in left:
                        left.discard(n)
                        group.append(n)
                        queue.append(n)
        out.append(group)
    return out


# ── One device's live mapping session ───────────────────────────────────
@dataclass
class Warning_:
    kind: str
    label: str
    at: float
    hazard_id: str

    def as_dict(self):
        return {"kind": self.kind, "label": self.label, "at": _iso(self.at), "hazard_id": self.hazard_id}


class Session:
    def __init__(self, device_id: str, mount: Mount = MOUNT, vmap: VoxelMap | None = None,
                 path: list[Vec] | None = None):
        self.device_id = device_id
        self.mount = mount
        self.nav = ShoeNav(mount)
        self.map = vmap or VoxelMap()
        self.path: list[Vec] = list(path or [])
        self.pending: list[tuple[float, int, float]] = []    # pings during the swing: (t, sensor, r)
        self.updated_at = time.time()
        self.warning: Warning_ | None = None
        self._warned: dict[str, float] = {}
        self._hz_cache: tuple[int, list[Hazard]] | None = None
        self._t_offset: float | None = None
        self.dirty = False
        self.warnings_given = 0
        self._fall_checked_for: float | None = None   # stumble already turned into an alert

    STILL_AFTER_STUMBLE_S = 30.0

    def gait(self) -> dict | None:
        g = gait_metrics(self.nav.strides)
        if g is not None:
            g["warnings"] = self.warnings_given
        return g

    def check_after_stumble(self, now: float | None = None) -> dict | None:
        """Shoe-mode fall check: a stumble followed by no steps for 30 s -> possible fall.

        The pendant's free-fall/impact detector can't run on a shoe (heel strikes look like falls),
        so the shoe asks a different question: did a trip just happen and has the wearer stopped walking?"""
        n, t = self.nav, self.nav.last_stumble_wall
        if t is None or t == self._fall_checked_for:
            return None
        now = now or time.time()
        if n.steps > n.steps_at_stumble + 1:          # walked on: they're fine
            self._fall_checked_for = t
            return None
        if now - t < self.STILL_AFTER_STUMBLE_S:
            return None
        self._fall_checked_for = t
        peak = n.strides[-1].mid_peak_g if n.strides else None
        return {"device_id": self.device_id, "peak_g": round(peak, 2) if peak else None,
                "label": f"Stumble, then no steps for {self.STILL_AFTER_STUMBLE_S:.0f} s"}

    def hazards(self) -> list[Hazard]:
        if self._hz_cache is None or self._hz_cache[0] != self.map.version:
            self._hz_cache = (self.map.version, self.map.hazards(self.path))
        return self._hz_cache[1]

    def _project(self, t: float, sensor: int, r: float, pose=None):
        x, q = pose or self.nav.pose_at(t)
        off, u = self.mount.beam(sensor)
        origin = add(x, qrot(q, off))
        self.map.integrate(origin, qrot(q, u), r, self.mount, qrot(q, (0.0, 0.0, 1.0)))

    def ingest(self, rows: list[list[float]]) -> dict | None:
        for row in rows:
            if len(row) < 7:
                continue
            t = row[0] / 1000.0
            if self._t_offset is not None and t + 1.0 < (self.nav.t or 0):   # device rebooted: millis reset
                self.nav.t = t
            phase = self.nav.update(t, (row[1], row[2], row[3]), (row[4], row[5], row[6]))
            if phase == "init":
                continue
            self._t_offset = 0.0
            for i, r_cm in enumerate(row[7:9]):
                if i >= len(self.mount.sonars) or r_cm is None or r_cm <= 0:
                    continue
                r = r_cm / 100.0
                if r < 0.02 or r > MAX_RANGE:
                    continue
                if phase == "swing":
                    self.pending.append((t, i, r))
                else:
                    self._project(t, i, r, (self.nav.x, self.nav.q))
            if phase == "step":
                for (pt, i, r) in self.pending:
                    self._project(pt, i, r)
                self.pending.clear()
                if not self.path or math.dist(self.path[-1][:2], self.nav.x[:2]) > 0.1:
                    self.path.append(tuple(round(c, 3) for c in self.nav.x))
        self.updated_at = time.time()
        self.dirty = True
        return self._check_warning()

    def _check_warning(self) -> dict | None:
        """Trip warning: a mapped hazard 0.2-0.9 m ahead within +-30 deg while walking."""
        if not self.nav.ready or time.time() - self.nav.last_step_t > 3.0:
            return None
        yaw, _ = yaw_pitch(self.nav.q)
        toe = add(self.nav.x, qrot(self.nav.q, (0.25, 0.0, 0.0)))
        best = None
        for h in self.hazards():
            dx, dy = h.x - toe[0], h.y - toe[1]
            d = math.hypot(dx, dy)
            ang = abs((math.atan2(dy, dx) - yaw + math.pi) % (2 * math.pi) - math.pi)
            if 0.15 <= d <= 0.9 and ang < 30 * DEG and (best is None or d < best[0]):
                best = (d, h)
        if best is None:
            return None
        h = best[1]
        now = time.time()
        if now - self._warned.get(h.id, 0) < 6.0:
            return None
        self._warned[h.id] = now
        self.warnings_given += 1
        what = {"new": "something new on the floor", "clutter": "a low obstacle",
                "edge": "a rug edge", "drop": "a step down"}.get(h.kind, "an obstacle")
        self.warning = Warning_(h.kind, f"Careful: {what}, about {round(best[0] * 10) * 10} cm ahead", now, h.id)
        return self.warning.as_dict()

    def pose(self) -> dict | None:
        if not self.nav.ready:
            return None
        yaw, pitch = yaw_pitch(self.nav.q)
        x = self.nav.x
        return {"x": round(x[0], 3), "y": round(x[1], 3), "z": round(x[2], 3),
                "yaw_deg": round(yaw / DEG, 1), "pitch_deg": round(pitch / DEG, 1)}

    def stats(self) -> dict:
        return {"points": len(self.map.occupied()), "steps": self.nav.steps,
                "distance_m": round(self.nav.distance, 2), "pings": self.map.pings,
                "hazards": len(self.hazards())}

    def live_warning(self) -> dict | None:
        if self.warning and time.time() - self.warning.at < 5.0:
            return self.warning.as_dict()
        return None

    def snapshot(self) -> dict:
        return {"device_id": self.device_id,
                "updated_at": _iso(self.updated_at),
                "points": self.map.points(),
                "path": [list(p) for p in self.path],
                "pose": self.pose(),
                "hazards": [h.as_dict() for h in self.hazards()],
                "stats": self.stats(),
                "warning": self.live_warning(),
                "gait": self.gait(),
                "room": self.map.bounds()}

    def to_json(self) -> dict:
        return {"device_id": self.device_id, "map": self.map.to_json(), "path": [list(p) for p in self.path]}

    @classmethod
    def from_json(cls, d: dict) -> "Session":
        return cls(d["device_id"], vmap=VoxelMap.from_json(d.get("map", {})),
                   path=[tuple(p) for p in d.get("path", [])])

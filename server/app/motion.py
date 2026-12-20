"""Fall replay: what the device's motion looked like around a fall, for the 3D view in the apps.

Every research-stream batch (POST /stream/{id}/frames) also lands in a 45 s ring buffer per device.
When a fall alert arrives, capture() finds the impact (largest |a|) in that buffer and cuts a clip
from 3 s before to 5 s after it. The pendant sends its alert after a 15 s countdown and the shoe
after 30 s of stillness, so the impact is still in the buffer when the alert comes in.

Orientation comes from a Mahony complementary filter (gyro integration, pulled toward the measured
gravity direction whenever |a| is close to 1 g). The clip carries, per frame, the rotation of the
device RELATIVE TO ITS POSE AT THE START OF THE CLIP, in a z-up world frame. Apps put that rotation on
a figure that starts upright, so the figure shows how the wearer's torso turned. It is the device's
rotation, not a body pose: yaw drifts a little, and it cannot tell a fall from a dropped pendant.

Drop height is free-fall time only (h = g t^2 / 2): a rough figure, reported as such.
"""
from __future__ import annotations

import math
from collections import deque
from typing import Optional

BUFFER_S = 45.0
PRE_S = 3.0
POST_S = 5.0
OUT_HZ = 50.0
G = 9.81
COLUMNS = ["t", "a", "ax", "ay", "az", "gx", "gy", "gz", "qw", "qx", "qy", "qz", "tilt"]

# device_id -> deque of [t_s, ax, ay, az, gx, gy, gz] on the device clock
buffers: dict[str, deque] = {}


def feed(device_id: str, rows: list[list[float]]) -> None:
    """rows as accepted by the research stream: [idx, t_us, ax, ay, az, gx, gy, gz, ...]."""
    buf = buffers.setdefault(device_id, deque())
    for r in rows:
        t = r[1] / 1e6
        if buf and t < buf[-1][0] - 1.0:      # device clock went back: it rebooted
            buf.clear()
        buf.append([t, *r[2:8]])
    while buf and buf[-1][0] - buf[0][0] > BUFFER_S:
        buf.popleft()


def newest_t(device_id: str) -> Optional[float]:
    buf = buffers.get(device_id)
    return buf[-1][0] if buf else None


# ── quaternions (w, x, y, z) ──────────────────────────────────────────────────────

def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def qnorm(q):
    n = math.sqrt(sum(v * v for v in q)) or 1.0
    return tuple(v / n for v in q)


def qrot(q, v):
    """Rotate vector v by unit quaternion q."""
    return qmul(qmul(q, (0.0, *v)), qconj(q))[1:]


def q_from_to(u, v):
    """Shortest rotation taking unit vector u to unit vector v."""
    d = sum(a * b for a, b in zip(u, v))
    if d < -0.999999:                         # opposite: any perpendicular axis
        axis = (1.0, 0.0, 0.0) if abs(u[0]) < 0.9 else (0.0, 1.0, 0.0)
        c = (u[1] * axis[2] - u[2] * axis[1], u[2] * axis[0] - u[0] * axis[2], u[0] * axis[1] - u[1] * axis[0])
        return qnorm((0.0, *c))
    c = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return qnorm((1.0 + d, *c))


def _unit(v):
    n = math.sqrt(sum(a * a for a in v))
    return tuple(a / n for a in v) if n > 1e-9 else (0.0, 0.0, 1.0)


def orientations(rows: list[list[float]], kp: float = 2.0) -> list[tuple]:
    """World-from-sensor quaternion per row (Mahony, no integral term). World z is up.

    The first 0.3 s set the starting attitude from gravity, so the clip should start before the fall."""
    n0 = max(1, sum(1 for r in rows if r[0] - rows[0][0] < 0.3))
    g0 = _unit([sum(r[i] for r in rows[:n0]) / n0 for i in (1, 2, 3)])
    q = q_from_to(g0, (0.0, 0.0, 1.0))
    out = [q]
    for prev, r in zip(rows, rows[1:]):
        dt = min(max(r[0] - prev[0], 0.0), 0.05)
        w = [math.radians(v) for v in r[4:7]]
        a = r[1:4]
        mag = math.sqrt(sum(v * v for v in a))
        if 0.85 < mag < 1.15:                 # only trust the accelerometer as "up" when not accelerating
            an = [v / mag for v in a]
            up = qrot(qconj(q), (0.0, 0.0, 1.0))   # world up seen in the sensor frame
            e = (an[1] * up[2] - an[2] * up[1], an[2] * up[0] - an[0] * up[2], an[0] * up[1] - an[1] * up[0])
            w = [w[i] + kp * e[i] for i in range(3)]
        q = qnorm(qmul(q, (1.0, w[0] * dt / 2, w[1] * dt / 2, w[2] * dt / 2)))
        out.append(q)
    return out


def tilt_deg(rel) -> float:
    """Angle between where 'up' started and where it is now, for a relative rotation."""
    z = qrot(rel, (0.0, 0.0, 1.0))[2]
    return math.degrees(math.acos(max(-1.0, min(1.0, z))))


def posture(tilt: float) -> str:
    return "upright" if tilt < 30 else "leaning" if tilt < 60 else "lying"


IMPACT_G = 2.5


def _impact_index(rows: list[list[float]], mags: list[float]) -> int:
    """The most recent hard impact (>= IMPACT_G), refined to the peak within 1 s around it, so an
    older bump in the 45 s buffer is not replayed. With no hard impact (a slump): the largest |a|."""
    hard = [i for i, m in enumerate(mags) if m >= IMPACT_G]
    if not hard:
        return max(range(len(rows)), key=mags.__getitem__)
    t = rows[hard[-1]][0]
    near = [i for i in range(len(rows)) if abs(rows[i][0] - t) <= 1.0]
    return max(near, key=mags.__getitem__)


def capture(device_id: str, pre_s: float = PRE_S, post_s: float = POST_S) -> Optional[dict]:
    """Clip around the biggest impact in the buffer, or None if there is not enough data."""
    buf = buffers.get(device_id)
    if not buf or len(buf) < 50:
        return None
    rows = list(buf)
    mags = [math.sqrt(r[1] ** 2 + r[2] ** 2 + r[3] ** 2) for r in rows]
    k = _impact_index(rows, mags)
    t_imp = rows[k][0]
    # Run the filter from a little before the clip so it has settled by the first frame.
    lead = [r for r in rows if t_imp - pre_s - 1.0 <= r[0] <= t_imp + post_s]
    qs = orientations(lead)
    first = next(i for i, r in enumerate(lead) if r[0] >= t_imp - pre_s)
    q0inv = qconj(qs[first])
    step = 1.0 / OUT_HZ
    frames, next_t = [], -1e9
    for r, q in zip(lead[first:], qs[first:]):
        if r[0] + 1e-6 < next_t:
            continue
        next_t = r[0] + step
        # Relative rotation in the world frame: R(t) * R(0)^-1, so the start pose is identity.
        rel = qnorm(qmul(q, q0inv))
        a = math.sqrt(r[1] ** 2 + r[2] ** 2 + r[3] ** 2)
        frames.append([round(r[0] - t_imp, 3), round(a, 3), *[round(v, 3) for v in r[1:4]],
                       *[round(v, 1) for v in r[4:7]], *[round(v, 4) for v in rel], round(tilt_deg(rel), 1)])
    if len(frames) < 10:
        return None
    # Free fall: the run of |a| < 0.6 g that ends within 0.3 s before the impact.
    ff_end = ff_start = None
    for i in range(k - 1, -1, -1):
        if t_imp - rows[i][0] > 1.5:
            break
        if mags[i] < 0.6:
            if ff_end is None:
                if t_imp - rows[i][0] > 0.3:
                    break
                ff_end = rows[i][0]
            ff_start = rows[i][0]
        elif ff_end is not None:
            break
    freefall_s = round(ff_end - ff_start, 3) if ff_end is not None else 0.0
    after = [f for f in frames if f[0] >= 1.5]
    still = None
    if len(after) >= 10:
        m = sum(f[1] for f in after) / len(after)
        still = math.sqrt(sum((f[1] - m) ** 2 for f in after) / len(after)) < 0.05
    last = [f for f in frames if f[0] >= frames[-1][0] - 1.0]
    final_tilt = sum(f[12] for f in last) / len(last)
    peak_rot = max(math.sqrt(f[5] ** 2 + f[6] ** 2 + f[7] ** 2) for f in frames)
    summary = {
        "peak_g": round(mags[k], 2),
        "freefall_s": freefall_s,
        "drop_m_rough": round(0.5 * G * freefall_s ** 2, 2) if freefall_s else None,
        "peak_rotation_dps": round(peak_rot),
        "final_tilt_deg": round(final_tilt),
        "posture": posture(final_tilt),
        "still_after": still,
        "pre_s": round(-frames[0][0], 2),
        "post_s": round(frames[-1][0], 2),
    }
    return {"device_id": device_id, "hz": OUT_HZ, "columns": COLUMNS, "frames": frames, "summary": summary,
            "note": "Device rotation relative to the start of the clip (world z up), not a body pose."}


# ── Simulated fall for demos (no hardware). Physically consistent: gyro is the derivative of the
#    rotation that the accelerometer's gravity vector follows. SYNTHETIC: never train on it. ────────

FALL_AXES = {"forward": (0, 1, 0, 1), "backward": (0, 1, 0, -1), "left": (1, 0, 0, -1), "right": (1, 0, 0, 1)}


def synth_fall(direction: str = "forward", hz: float = 100.0, seed: int = 7) -> list[list[float]]:
    """[t_s, ax, ay, az, gx, gy, gz] for ~10 s: stand 3.5 s, topple 0.7 s, impact, lie still."""
    import random
    rng = random.Random(seed)
    ax_x, ax_y, ax_z, sign = FALL_AXES.get(direction, FALL_AXES["forward"])
    axis = (float(ax_x), float(ax_y), float(ax_z))
    t_start, dur = 3.5, 0.7
    rows = []
    n = int(10.0 * hz)
    for i in range(n):
        t = i / hz
        u = min(max((t - t_start) / dur, 0.0), 1.0)
        ease = u * u * (3 - 2 * u) if u < 1 else 1.0
        theta = sign * math.radians(88) * ease                       # topple to nearly flat
        dtheta = sign * math.radians(88) * 6 * u * (1 - u) / dur if 0 < u < 1 else 0.0
        q = (math.cos(theta / 2), *(c * math.sin(theta / 2) for c in axis))
        up = qrot(qconj(q), (0.0, 0.0, 1.0))                          # gravity seen by the tilted sensor
        scale = 1.0
        if 0.35 < u < 1.0:
            scale = 0.25                                              # the drop: close to free fall
        t_imp = t_start + dur
        spike = 0.0
        if t_imp <= t < t_imp + 0.06:
            spike = 4.2 * math.exp(-(t - t_imp) / 0.02)
        noise = 0.012 if t < t_start else 0.008 if t > t_imp + 0.5 else 0.04
        a = [v * scale + rng.gauss(0, noise) for v in up]
        a = [a[0] + spike * 0.6, a[1] + spike * 0.2, a[2] + spike * 0.75]
        w = [math.degrees(dtheta) * c + rng.gauss(0, 0.6) for c in axis]
        if t_imp <= t < t_imp + 0.1:
            w = [v + rng.gauss(0, 120) for v in w]
        rows.append([t, *[round(v, 4) for v in a], *[round(v, 2) for v in w]])
    return rows

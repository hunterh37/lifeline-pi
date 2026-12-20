"""Tiny pure-Python vector / quaternion helpers (no numpy, so the relay stays light)."""
from __future__ import annotations

import math

Vec = tuple[float, float, float]
Quat = tuple[float, float, float, float]   # (w, x, y, z)

G = 9.80665


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def qmul(a: Quat, b: Quat) -> Quat:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def qconj(q: Quat) -> Quat:
    return (q[0], -q[1], -q[2], -q[3])


def qnormalize(q: Quat) -> Quat:
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return (q[0] / n, q[1] / n, q[2] / n, q[3] / n)


def qrot(q: Quat, v: Vec) -> Vec:
    """Rotate body-frame vector v into the world frame."""
    w, x, y, z = q
    # v' = v + 2w(r x v) + 2 r x (r x v)
    r = (x, y, z)
    t = scale(cross(r, v), 2.0)
    return add(add(v, scale(t, w)), cross(r, t))


def qfrom_axis_angle(axis: Vec, angle: float) -> Quat:
    n = norm(axis)
    if n < 1e-12 or abs(angle) < 1e-12:
        return (1.0, 0.0, 0.0, 0.0)
    s = math.sin(angle / 2) / n
    return (math.cos(angle / 2), axis[0] * s, axis[1] * s, axis[2] * s)


def qfrom_rotvec(v: Vec) -> Quat:
    return qfrom_axis_angle(v, norm(v))


def qto_rotvec(q: Quat) -> Vec:
    if q[0] < 0:
        q = (-q[0], -q[1], -q[2], -q[3])
    s = math.sqrt(q[1] ** 2 + q[2] ** 2 + q[3] ** 2)
    if s < 1e-12:
        return (0.0, 0.0, 0.0)
    angle = 2 * math.atan2(s, q[0])
    return (q[1] / s * angle, q[2] / s * angle, q[3] / s * angle)


def qfrom_euler(yaw: float, pitch: float, roll: float = 0.0) -> Quat:
    """Z-Y-X intrinsic. pitch > 0 = nose (toe) UP, i.e. rotation about +y is negated."""
    qz = qfrom_axis_angle((0, 0, 1), yaw)
    qy = qfrom_axis_angle((0, 1, 0), -pitch)
    qx = qfrom_axis_angle((1, 0, 0), roll)
    return qmul(qmul(qz, qy), qx)


def yaw_pitch(q: Quat) -> tuple[float, float]:
    fwd = qrot(q, (1.0, 0.0, 0.0))
    yaw = math.atan2(fwd[1], fwd[0])
    pitch = math.atan2(fwd[2], math.hypot(fwd[0], fwd[1]))
    return yaw, pitch

"""Gait metrics from foot-mounted strides: speed, cadence, stride length, variability, stumbles.

One shoe sees one foot, so every detected foot-flat ends a STRIDE (two steps). Cadence in
steps/min is therefore 120 / stride time.

Fall-risk band is a SCREENING indicator built from published cut-offs, not a diagnosis:
  - gait speed < 0.8 m/s is associated with higher fall risk in older adults; >= 1.0 m/s is typical
    of healthy community walkers (Studenski et al., JAMA 2011; Montero-Odasso et al., 2005).
  - stride-time variability (coefficient of variation) above ~4 % is linked to falls
    (Hausdorff, J Neuroeng Rehabil 2005).
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass

MIN_STRIDE_T, MAX_STRIDE_T = 0.6, 2.5     # outside this the stride spans a pause, not walking
MIN_STRIDES = 6                           # need a few strides before reporting anything


@dataclass
class Stride:
    t_end: float          # device time at foot-flat (s)
    length: float         # horizontal foot displacement (m)
    duration: float       # previous foot-flat -> this foot-flat (s)
    mid_peak_g: float     # largest |acc| in the middle of the swing (a toe catching something)
    stumble: bool = False


def is_stumble(length: float, duration: float, mid_peak_g: float, recent: list[Stride]) -> bool:
    """A trip: the foot is jolted mid-swing AND the stride is cut short compared with this walk.

    Heel strike happens at the END of the swing and is excluded from mid_peak_g, so a normal stride
    should not trip this. Both conditions must hold, to keep false alarms rare.
    """
    walking = [s.length for s in recent[-10:] if MIN_STRIDE_T <= s.duration <= MAX_STRIDE_T]
    if len(walking) < 4:
        return False
    return mid_peak_g >= 2.5 and length < 0.6 * statistics.median(walking)


def metrics(strides: list[Stride], window: int = 40) -> dict | None:
    walk = [s for s in strides if MIN_STRIDE_T <= s.duration <= MAX_STRIDE_T and not s.stumble][-window:]
    if len(walk) < MIN_STRIDES:
        return None
    t = [s.duration for s in walk]
    L = [s.length for s in walk]
    t_mean = statistics.fmean(t)
    speed = statistics.fmean(s.length / s.duration for s in walk)
    cv = statistics.pstdev(t) / t_mean * 100 if t_mean else 0.0
    reasons = []
    if speed < 0.8:
        reasons.append(f"walking speed {speed:.2f} m/s is below 0.8 m/s")
    elif speed < 1.0:
        reasons.append(f"walking speed {speed:.2f} m/s is a little slow")
    if cv > 4.0:
        reasons.append(f"stride timing varies {cv:.1f} % (steady is under 4 %)")
    stumbles = sum(1 for s in strides if s.stumble)
    if stumbles:
        reasons.append(f"{stumbles} stumble{'s' if stumbles > 1 else ''} detected")
    if speed < 0.8 or cv > 6.0 or stumbles >= 2:
        band = "elevated"
    elif speed < 1.0 or cv > 4.0 or stumbles:
        band = "moderate"
    else:
        band = "low"
    return {"strides": len(walk),
            "speed_mps": round(speed, 2),
            "cadence_spm": round(120 / t_mean, 1),
            "stride_m": round(statistics.fmean(L), 2),
            "stride_cv_pct": round(cv, 1),
            "stumbles": stumbles,
            "risk": band,
            "reasons": reasons or ["steady pace and rhythm"]}

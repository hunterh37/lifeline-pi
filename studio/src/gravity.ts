// Gravity sanity check: when the device is still, the acceleration magnitude must read about 1 g.
// It catches a wrong scale or range setting (e.g. the sensor left at +-2 g while the firmware
// scales for +-16 g, which makes every sample read 8x too large) that sample-rate and loss
// figures cannot see.
//
// "Still" is judged relative to the signal itself (spread / median), so the test still finds the
// quiet moments when the scale is wrong by a constant factor.

import type { Level } from "./qc";

/** A window counts as still when the spread of |a| is at most this fraction of its median. */
export const STILL_CV = 0.04;
export const REST_OK_G: [number, number] = [0.9, 1.1];
export const REST_WARN_G: [number, number] = [0.8, 1.2];

export interface RestResult {
  /** Median |a| (g) in the stillest window, or null when no window was still enough. */
  rest_g: number | null;
  /** Spread / median of |a| in the stillest window that was looked at (null: too little data). */
  cv: number | null;
  window_samples: number;
}

/** Looks for the stillest window of `win` samples (half-overlapping) in an |a| series. */
export function restMagnitude(amag: ArrayLike<number>, win = 100): RestResult {
  const n = amag.length;
  if (n < win) return { rest_g: null, cv: null, window_samples: win };
  let best: { cv: number; median: number } | null = null;
  const buf = new Float64Array(win);
  for (let start = 0; start + win <= n; start += Math.max(1, win >> 1)) {
    let sum = 0, ok = true;
    for (let i = 0; i < win; i++) {
      const v = amag[start + i];
      if (!Number.isFinite(v)) { ok = false; break; }
      buf[i] = v;
      sum += v;
    }
    if (!ok) continue;
    const mean = sum / win;
    let ss = 0;
    for (let i = 0; i < win; i++) ss += (buf[i] - mean) ** 2;
    const sd = Math.sqrt(ss / (win - 1));
    const sorted = Float64Array.from(buf).sort();
    const median = (sorted[(win - 1) >> 1] + sorted[win >> 1]) / 2;
    if (median <= 1e-6) continue;
    const cv = sd / median;
    if (!best || cv < best.cv) best = { cv, median };
  }
  if (!best) return { rest_g: null, cv: null, window_samples: win };
  return { rest_g: best.cv <= STILL_CV ? best.median : null, cv: best.cv, window_samples: win };
}

export function restLevel(rest_g: number | null): Level {
  if (rest_g === null) return "info";
  if (rest_g >= REST_OK_G[0] && rest_g <= REST_OK_G[1]) return "ok";
  if (rest_g >= REST_WARN_G[0] && rest_g <= REST_WARN_G[1]) return "warn";
  return "fail";
}

/** Plain-language reading of a rest value that is off, naming the likely cause when it is a
 *  power of two (a range setting that did not take effect). */
export function restExplanation(rest_g: number): string {
  const ratio = rest_g;                       // expected 1 g
  const pow = Math.round(Math.log2(ratio));
  const near = Math.abs(ratio / 2 ** pow - 1) < 0.12;
  if (pow !== 0 && near)
    return `Reads ${2 ** Math.abs(pow)}x too ${pow > 0 ? "large" : "small"}: the sensor's range setting does not match the firmware's scale. Do not use this data; restart or reflash the device.`;
  return "A still device must read about 1 g. The scale or calibration is off: do not trust amplitudes from this device until it is fixed.";
}

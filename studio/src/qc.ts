// Turns relay stream statistics into labelled pass / warn / fail checks for the QC panel.
// Thresholds are first-pass engineering choices for 100 Hz fall-detection data, not standards.

import { restExplanation, restLevel, type RestResult } from "./gravity";
import type { StreamSummary } from "./relay";

export type Level = "ok" | "warn" | "fail" | "info";

export interface Check {
  label: string;
  value: string;
  level: Level;
  why: string;
}

const fmt = (v: number | null | undefined, unit = "", digits = 1) =>
  v === null || v === undefined ? "–" : `${v.toFixed(digits)}${unit}`;

function band(v: number | null, warn: number, fail: number): Level {
  if (v === null) return "info";
  return v >= fail ? "fail" : v >= warn ? "warn" : "ok";
}

export function qcChecks(s: StreamSummary, rest: RestResult | null = null): Check[] {
  const q = s.qc;
  const fifo = s.timing === "fifo";
  const checks: Check[] = [
    {
      label: "Receiving",
      value: s.live ? "live" : "no data for 3 s+",
      level: s.live ? "ok" : "fail",
      why: "Batches arrive about every 200 ms when the device is streaming.",
    },
    {
      label: "Sample rate",
      value: fmt(q.rate_hz, " Hz", 2),
      level: q.rate_hz === null ? "info" : Math.abs(q.rate_hz - 100) <= 2 ? "ok" : Math.abs(q.rate_hz - 100) <= 5 ? "warn" : "fail",
      why: fifo
        ? "Measured on the reconstructed timestamps: tracks the BMI160's own ODR estimate."
        : "Device-clock rate over the last 5 s; target 100 Hz.",
    },
    {
      label: "Lost samples",
      value: fmt(q.lost_pct, " %", 2),
      level: band(q.lost_pct, 0.1, 1),
      why: "Gaps in the acquisition counter: sensor FIFO overflow, device buffer overflow or network loss.",
    },
    {
      label: "Clipped",
      value: fmt(q.clipped_pct, " %", 2),
      level: q.clipped_pct === null ? "info" : q.clipped_pct === 0 ? "ok" : q.clipped_pct < 0.5 ? "warn" : "fail",
      why: `Samples at ≥99.5 % of full scale (±${s.accel_range_g} g, ±${s.gyro_range_dps} °/s). Clipped impacts understate peak g.`,
    },
    {
      label: "Timing jitter (SD)",
      value: fmt(q.dt_ms_std, " ms", 2),
      level: fifo ? "info" : band(q.dt_ms_std, 1, 3),
      why: fifo
        ? "Not meaningful here: FIFO timestamps are reconstructed, so this measures the reconstruction."
        : "Spread of the time between consecutive samples (nominal 10 ms).",
    },
    {
      label: "Late samples",
      value: fmt(q.late_pct, " %", 2),
      level: fifo ? "info" : band(q.late_pct, 1, 5),
      why: "Share of sample gaps longer than 15 ms.",
    },
  ];
  if (rest) {
    const level = restLevel(rest.rest_g);
    checks.splice(4, 0, {
      label: "Acceleration at rest",
      value: rest.rest_g === null ? "not still" : `${rest.rest_g.toFixed(2)} g`,
      level,
      why: rest.rest_g === null
        ? "No still second in the last 5 s, so the scale cannot be checked right now. Hold the device still for a moment."
        : level === "ok" ? "Stillest second of the last 5 s reads about 1 g, as gravity should."
        : restExplanation(rest.rest_g),
    });
  }
  if (s.device_dropped_samples > 0)
    checks.push({
      label: "Dropped on device",
      value: String(s.device_dropped_samples),
      level: "warn",
      why: "The device's 10 s buffer overflowed (no network). These samples are gone.",
    });
  if (s.reboots > 0)
    checks.push({ label: "Device reboots", value: String(s.reboots), level: "warn", why: "Boot id changed during streaming." });
  if (s.malformed_rows > 0)
    checks.push({ label: "Malformed rows", value: String(s.malformed_rows), level: "warn", why: "Rows the relay could not parse." });
  return checks;
}

export function overall(checks: Check[]): Level {
  if (checks.some((c) => c.level === "fail")) return "fail";
  if (checks.some((c) => c.level === "warn")) return "warn";
  return "ok";
}

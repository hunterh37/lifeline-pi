import { describe, expect, it } from "vitest";
import { restExplanation, restLevel, restMagnitude } from "../gravity";
import { qcChecks, overall } from "../qc";
import type { StreamSummary } from "../relay";

/** Deterministic noise in [-1, 1]. */
function noise(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return (s / 4294967296) * 2 - 1;
  };
}

/** 3 s walking-like signal, then 2 s still, at a given scale factor. */
function signal(scale: number, stillNoise = 0.01): number[] {
  const rnd = noise(7);
  const out: number[] = [];
  for (let i = 0; i < 300; i++) out.push(scale * (1 + 0.35 * Math.sin((2 * Math.PI * 2 * i) / 100) + 0.05 * rnd()));
  for (let i = 0; i < 200; i++) out.push(scale * (1 + stillNoise * rnd()));
  return out;
}

describe("gravity check", () => {
  it("reads about 1 g in the still part of a correctly scaled signal", () => {
    const r = restMagnitude(signal(1));
    expect(r.rest_g).not.toBeNull();
    expect(r.rest_g!).toBeCloseTo(1, 2);
    expect(restLevel(r.rest_g)).toBe("ok");
  });

  it("catches the +-2 g range under a +-16 g scale: 8 g at rest", () => {
    const r = restMagnitude(signal(8));
    expect(r.rest_g!).toBeCloseTo(8, 1);           // still found: stillness is judged relative to the signal
    expect(restLevel(r.rest_g)).toBe("fail");
    expect(restExplanation(r.rest_g!)).toContain("8x too large");
    expect(restExplanation(0.5)).toContain("2x too small");
    expect(restExplanation(1.3)).toContain("about 1 g");
  });

  it("does not judge the scale while the device keeps moving", () => {
    const moving = signal(1).slice(0, 300);
    const r = restMagnitude(moving);
    expect(r.rest_g).toBeNull();
    expect(r.cv!).toBeGreaterThan(0.04);
    expect(restLevel(r.rest_g)).toBe("info");
  });

  it("needs a full window and skips windows with lost samples", () => {
    expect(restMagnitude([1, 1, 1]).rest_g).toBeNull();
    const gappy = signal(1);
    for (let i = 300; i < 500; i += 30) gappy[i] = NaN;   // a gap in every still window
    expect(restMagnitude(gappy).rest_g).toBeNull();
  });

  it("grades small offsets as a warning, not a failure", () => {
    expect(restLevel(1.05)).toBe("ok");
    expect(restLevel(0.85)).toBe("warn");
    expect(restLevel(1.25)).toBe("fail");
  });

  it("puts the result in the live QC panel and fails the panel on a wrong scale", () => {
    const s = {
      device_id: "d", imu: "BMI160", timing: "fifo", accel_range_g: 16, gyro_range_dps: 2000, live: true,
      batches: 1, samples: 500, lost_samples: 0, duplicate_samples: 0, device_dropped_samples: 0, clipped_samples: 0,
      reboots: 0, malformed_rows: 0, first_recv: 0, last_recv: 0, subscribers: 1,
      qc: { window_s: 5, samples: 500, rate_hz: 100, dt_ms_mean: 10, dt_ms_std: 0.5, dt_ms_max: 11, late_pct: 0, lost_pct: 0, clipped_pct: 0, arrival_hz: 100 },
    } as StreamSummary;
    const good = qcChecks(s, restMagnitude(signal(1)));
    expect(good.find((c) => c.label === "Acceleration at rest")?.level).toBe("ok");
    expect(overall(good)).toBe("ok");
    const bad = qcChecks(s, restMagnitude(signal(8)));
    expect(bad.find((c) => c.label === "Acceleration at rest")?.value).toMatch(/^(7\.9|8\.0)\d g$/);   // median of a noisy 8 g
    expect(overall(bad)).toBe("fail");
    expect(qcChecks(s).some((c) => c.label === "Acceleration at rest")).toBe(false);
  });
});

import { describe, expect, it } from "vitest";
import { SeriesBuffer } from "../series";
import { qcChecks, overall } from "../qc";
import type { SamplesEvent, StreamSummary } from "../relay";

const ev = (idx: number[], az = 1): SamplesEvent => ({
  event: "samples", device_id: "d", recv: 0, idx, t_us: idx.map((i) => i * 10_000),
  ax: idx.map(() => 0), ay: idx.map(() => 0), az: idx.map(() => az),
  gx: idx.map(() => 0), gy: idx.map(() => 0), gz: idx.map(() => 0),
});

describe("SeriesBuffer", () => {
  it("windows relative to the newest sample and computes |a|", () => {
    const b = new SeriesBuffer(100);
    b.push(ev([0, 1, 2, 3, 4], 2));
    const [x, amag] = b.window(0.025, ["amag"]);
    expect(x.map((v) => Math.round((v as number) * 1000))).toEqual([-20, -10, 0]);
    expect(amag).toEqual([2, 2, 2]);
  });

  it("inserts a break (null) where samples were lost", () => {
    const b = new SeriesBuffer(100);
    b.push(ev([0, 1, 5, 6]));
    const [x, az] = b.window(1, ["az"]);
    expect(az).toEqual([1, 1, null, 1, 1]);
    expect(x.length).toBe(5);
  });

  it("keeps only the newest cap samples", () => {
    const b = new SeriesBuffer(10);
    b.push(ev(Array.from({ length: 25 }, (_, i) => i)));
    expect(b.window(100, ["az"])[0].length).toBe(10);
  });
});

const summary = (over: Partial<StreamSummary["qc"]> = {}, rest: Partial<StreamSummary> = {}): StreamSummary => ({
  device_id: "d", imu: "BMI160", timing: "polled", accel_range_g: 16, gyro_range_dps: 2000, live: true,
  batches: 1, samples: 500, lost_samples: 0, duplicate_samples: 0, device_dropped_samples: 0,
  clipped_samples: 0, reboots: 0, malformed_rows: 0, first_recv: 0, last_recv: 0, subscribers: 1,
  qc: { window_s: 5, samples: 500, rate_hz: 100, dt_ms_mean: 10, dt_ms_std: 0.2, dt_ms_max: 11,
        late_pct: 0, lost_pct: 0, clipped_pct: 0, arrival_hz: 100, ...over },
  ...rest,
});

describe("qcChecks", () => {
  it("passes a clean 100 Hz stream", () => {
    expect(overall(qcChecks(summary()))).toBe("ok");
  });
  it("fails on loss and clipping", () => {
    const c = qcChecks(summary({ lost_pct: 2, clipped_pct: 1 }));
    expect(c.find((x) => x.label === "Lost samples")!.level).toBe("fail");
    expect(c.find((x) => x.label === "Clipped")!.level).toBe("fail");
  });
  it("does not grade jitter for FIFO-reconstructed timestamps", () => {
    const c = qcChecks(summary({ dt_ms_std: 9 }, { timing: "fifo" }));
    expect(c.find((x) => x.label.startsWith("Timing jitter"))!.level).toBe("info");
  });
});

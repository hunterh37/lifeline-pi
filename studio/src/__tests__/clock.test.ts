import { describe, expect, it } from "vitest";
import { ClockSync } from "../session/clock";

describe("ClockSync (minimum-delay filter)", () => {
  it("recovers offset + fastest delay and maps device time to host time", () => {
    const c = new ClockSync();
    const offset = 1_700_000_000_000;                 // true host - device offset, ms
    const delays = [180, 95, 240, 120, 400, 95.5, 130];
    delays.forEach((d, i) => {
      const deviceUs = (1000 + i * 200) * 1000;
      c.add(deviceUs / 1000 + offset + d, deviceUs);
    });
    const e = c.estimate();
    expect(e.method).toBe("min-delay");
    expect(e.batches).toBe(delays.length);
    expect(e.offset_ms).toBeCloseTo(offset + 95, 6);   // cannot remove the fastest batch's delay
    expect(e.delay_median_ms).toBeCloseTo(130 - 95, 6);
    expect(c.toHost(5_000_000)).toBeCloseTo(5000 + offset + 95, 6);
    expect(e.drift_ms).toBeNull();                     // too few batches to say
  });

  it("reports drift between the first and last third", () => {
    const c = new ClockSync();
    for (let i = 0; i < 90; i++) {
      const deviceUs = i * 200_000;
      const drift = i * 0.5;                           // host gains 0.5 ms per batch on the device
      c.add(deviceUs / 1000 + 5000 + drift + 100 + (i % 3) * 20, deviceUs);
    }
    const e = c.estimate();
    expect(e.drift_ms).toBeCloseTo(30, 6);             // min of last third (i=60) - min of first third (i=0)
    expect(e.span_s).toBeGreaterThan(17);
  });

  it("is empty before the first batch", () => {
    const c = new ClockSync();
    expect(c.estimate().offset_ms).toBeNull();
    expect(Number.isNaN(c.toHost(1))).toBe(true);
  });
});

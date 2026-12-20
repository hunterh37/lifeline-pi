// Maps the device clock (t_us, microseconds since boot) onto the Studio host clock.
//
// Method: one-way MINIMUM-DELAY filter. Every batch gives one observation
//     o = host arrival time - device time of the newest sample in the batch
//       = (true clock offset) + (delay of that batch through Wi-Fi, relay and WebSocket)
// Delay is never negative, so the smallest o seen is the best estimate of the offset. What this
// does NOT do: it cannot remove the delay of the fastest batch (so mapped IMU times are late by
// that much, typically 0.1-0.3 s through a tunnel), and it does not correct clock drift between
// the device crystal and the computer. Both are reported so a recording can be judged; exact
// alignment needs a sync event visible in both streams.

export interface ClockEstimate {
  method: "min-delay";
  /** host_ms ~= device_us / 1000 + offset_ms; null until a batch has arrived. */
  offset_ms: number | null;
  batches: number;
  /** Extra delay above the fastest batch: median and 90th percentile. */
  delay_median_ms: number | null;
  delay_p90_ms: number | null;
  /** Fastest-batch offset in the last third minus the first third: drift plus changes in the
   *  network path. Null for short recordings (fewer than 30 batches). */
  drift_ms: number | null;
  span_s: number;
}

function quantile(sorted: number[], q: number): number {
  const i = (sorted.length - 1) * q;
  const lo = Math.floor(i), hi = Math.ceil(i);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (i - lo);
}

export class ClockSync {
  private host: number[] = [];
  private obs: number[] = [];
  private min = Infinity;

  add(hostArrivalMs: number, deviceUs: number) {
    const o = hostArrivalMs - deviceUs / 1000;
    this.host.push(hostArrivalMs);
    this.obs.push(o);
    if (o < this.min) this.min = o;
  }

  get count() {
    return this.obs.length;
  }

  /** Device time -> host time (epoch ms), or NaN before the first batch. */
  toHost(deviceUs: number): number {
    return this.obs.length ? deviceUs / 1000 + this.min : NaN;
  }

  estimate(): ClockEstimate {
    const n = this.obs.length;
    if (!n)
      return { method: "min-delay", offset_ms: null, batches: 0, delay_median_ms: null, delay_p90_ms: null, drift_ms: null, span_s: 0 };
    const delays = this.obs.map((o) => o - this.min).sort((a, b) => a - b);
    let drift: number | null = null;
    if (n >= 30) {
      const third = Math.floor(n / 3);
      const early = Math.min(...this.obs.slice(0, third));
      const late = Math.min(...this.obs.slice(n - third));
      drift = late - early;
    }
    return {
      method: "min-delay",
      offset_ms: this.min,
      batches: n,
      delay_median_ms: quantile(delays, 0.5),
      delay_p90_ms: quantile(delays, 0.9),
      drift_ms: drift,
      span_s: (this.host[n - 1] - this.host[0]) / 1000,
    };
  }
}

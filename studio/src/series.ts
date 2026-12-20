// Fixed-capacity time-series buffer for live plotting. Lost samples (gaps in idx) become a
// null point so the plot shows a break instead of drawing a line across missing data.

import type { SamplesEvent } from "./relay";

export const CHANNELS = ["ax", "ay", "az", "amag", "gx", "gy", "gz"] as const;
export type Channel = (typeof CHANNELS)[number];

export class SeriesBuffer {
  readonly cap: number;
  private t: Float64Array;
  private ch: Record<Channel, Float64Array>;
  private head = 0;      // next write position
  private len = 0;
  private lastIdx: number | null = null;
  private lastT = 0;

  constructor(cap = 6000) {
    this.cap = cap;
    this.t = new Float64Array(cap);
    this.ch = Object.fromEntries(CHANNELS.map((c) => [c, new Float64Array(cap)])) as Record<Channel, Float64Array>;
  }

  clear() {
    this.head = this.len = 0;
    this.lastIdx = null;
  }

  private put(t: number, v: Record<Channel, number>) {
    this.t[this.head] = t;
    for (const c of CHANNELS) this.ch[c][this.head] = v[c];
    this.head = (this.head + 1) % this.cap;
    this.len = Math.min(this.len + 1, this.cap);
  }

  push(e: SamplesEvent) {
    for (let i = 0; i < e.idx.length; i++) {
      const t = e.t_us[i] / 1e6;
      if (this.lastIdx !== null && (e.idx[i] < this.lastIdx || t < this.lastT - 1)) this.clear(); // reboot
      if (this.lastIdx !== null && e.idx[i] > this.lastIdx + 1) {
        const nan = Object.fromEntries(CHANNELS.map((c) => [c, NaN])) as Record<Channel, number>;
        this.put((this.lastT + t) / 2, nan);   // break the line at the gap
      }
      const ax = e.ax[i], ay = e.ay[i], az = e.az[i];
      this.put(t, { ax, ay, az, amag: Math.hypot(ax, ay, az), gx: e.gx[i], gy: e.gy[i], gz: e.gz[i] });
      this.lastIdx = e.idx[i];
      this.lastT = t;
    }
  }

  get latestT() {
    return this.len ? this.lastT : 0;
  }

  /** Samples within the last windowS seconds, x relative to the newest sample (<= 0). */
  window(windowS: number, channels: Channel[]): (number | null)[][] {
    const xs: number[] = [];
    const ys: (number | null)[][] = channels.map(() => []);
    const end = this.lastT;
    for (let k = 0; k < this.len; k++) {
      const i = (this.head - this.len + k + this.cap) % this.cap;
      const x = this.t[i] - end;
      if (x < -windowS) continue;
      xs.push(x);
      channels.forEach((c, j) => {
        const v = this.ch[c][i];
        ys[j].push(Number.isNaN(v) ? null : v);
      });
    }
    return [xs, ...ys];
  }
}

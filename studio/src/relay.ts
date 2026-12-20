// Relay API client: device list (HTTP) and live sample stream (WebSocket, auto-reconnect).

import { runLive, type LiveEvent, type LiveStatus } from "./liveSocket";

export interface StreamQc {
  window_s: number;
  samples: number;
  rate_hz: number | null;
  dt_ms_mean: number | null;
  dt_ms_std: number | null;
  dt_ms_max: number | null;
  late_pct: number | null;
  lost_pct: number | null;
  clipped_pct: number | null;
  arrival_hz: number;
}

export interface StreamSummary {
  device_id: string;
  imu: string;
  timing: "polled" | "fifo" | string;
  accel_range_g: number;
  gyro_range_dps: number;
  live: boolean;
  batches: number;
  samples: number;
  lost_samples: number;
  duplicate_samples: number;
  device_dropped_samples: number;
  clipped_samples: number;
  reboots: number;
  malformed_rows: number;
  first_recv: number | null;
  last_recv: number | null;
  subscribers: number;
  qc: StreamQc;
}

export interface SamplesEvent {
  event: "samples";
  device_id: string;
  recv: number;
  idx: number[];
  t_us: number[];
  ax: number[]; ay: number[]; az: number[];
  gx: number[]; gy: number[]; gz: number[];
}

export interface RelayConfig {
  url: string;     // http(s)://host[:port]
  token: string;
}

const KEY = "lifeline.studio.relay";

export function loadConfig(): RelayConfig {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "null");
    if (saved?.url) return saved;
  } catch { /* ignore */ }
  return { url: import.meta.env.VITE_RELAY_URL || "http://localhost:8000", token: "" };
}

export function saveConfig(c: RelayConfig) {
  localStorage.setItem(KEY, JSON.stringify(c));
}

function base(c: RelayConfig) {
  return c.url.replace(/\/+$/, "");
}

export async function fetchDevices(c: RelayConfig): Promise<StreamSummary[]> {
  const r = await fetch(`${base(c)}/stream/devices`, {
    headers: c.token ? { "X-Stream-Token": c.token } : {},
  });
  if (r.status === 401) throw new Error("Relay refused the stream token");
  if (!r.ok) throw new Error(`Relay answered ${r.status}`);
  return r.json();
}

export function liveUrl(c: RelayConfig, deviceId: string) {
  const u = new URL(`${base(c)}/stream/live/${encodeURIComponent(deviceId)}`);
  u.protocol = u.protocol === "https:" ? "wss:" : "ws:";
  if (c.token) u.searchParams.set("token", c.token);
  return u.toString();
}

export type { LiveStatus } from "./liveSocket";

export interface LiveHandlers {
  /** arrivalHostMs: host-clock time (epoch ms) at which the batch reached this computer. */
  onSamples: (e: SamplesEvent, arrivalHostMs: number) => void;
  onStats: (s: StreamSummary) => void;
  onStatus: (s: LiveStatus) => void;
}

/** Subscribes to one device; reconnects with backoff. Returns a function that closes it.
 *  The socket lives in a Web Worker so arrival times are not delayed by a busy page; if the
 *  worker cannot be created the socket runs on the page instead. */
export function subscribe(c: RelayConfig, deviceId: string, h: LiveHandlers): () => void {
  const url = liveUrl(c, deviceId);
  const dispatch = (e: LiveEvent) => {
    if (e.type === "samples") h.onSamples(e.data, e.arrival);
    else if (e.type === "stats") h.onStats(e.data);
    else h.onStatus(e.status);
  };
  let worker: Worker;
  try {
    worker = new Worker(new URL("./relayWorker.ts", import.meta.url), { type: "module" });
  } catch {
    return runLive(url, dispatch);
  }
  let closed = false;
  let fallbackStop: (() => void) | null = null;
  worker.onmessage = (m: MessageEvent<LiveEvent>) => { if (!closed) dispatch(m.data); };
  worker.onerror = () => {                       // worker script failed to load: run on the page
    if (closed || fallbackStop) return;
    worker.terminate();
    fallbackStop = runLive(url, dispatch);
  };
  worker.postMessage({ cmd: "open", url });
  return () => {
    closed = true;
    if (fallbackStop) { fallbackStop(); return; }
    worker.postMessage({ cmd: "close" });
    setTimeout(() => worker.terminate(), 500);
  };
}

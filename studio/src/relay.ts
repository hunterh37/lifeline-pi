// Relay API client: device list (HTTP) and live sample stream (WebSocket, auto-reconnect).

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

export type LiveStatus = "connecting" | "open" | "closed" | "refused";

export interface LiveHandlers {
  onSamples: (e: SamplesEvent) => void;
  onStats: (s: StreamSummary) => void;
  onStatus: (s: LiveStatus) => void;
}

/** Subscribes to one device; reconnects with backoff. Returns a function that closes it. */
export function subscribe(c: RelayConfig, deviceId: string, h: LiveHandlers): () => void {
  let ws: WebSocket | null = null;
  let stopped = false;
  let delay = 500;
  let ping: number | undefined;
  let retry: number | undefined;

  const connect = () => {
    h.onStatus("connecting");
    ws = new WebSocket(liveUrl(c, deviceId));
    ws.onopen = () => {
      delay = 500;
      h.onStatus("open");
      ping = window.setInterval(() => ws?.readyState === WebSocket.OPEN && ws.send("ping"), 20000);
    };
    ws.onmessage = (m) => {
      const msg = JSON.parse(m.data);
      if (msg.event === "samples") h.onSamples(msg);
      else if (msg.event === "stats") h.onStats(msg.data);
    };
    ws.onclose = (ev) => {
      window.clearInterval(ping);
      if (stopped) return;
      if (ev.code === 4401) { h.onStatus("refused"); return; }
      h.onStatus("closed");
      retry = window.setTimeout(connect, delay);
      delay = Math.min(delay * 2, 10000);
    };
  };
  connect();
  return () => {
    stopped = true;
    window.clearTimeout(retry);
    window.clearInterval(ping);
    ws?.close();
  };
}

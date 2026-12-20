// The live WebSocket to the relay, with reconnect. No DOM use, so the same code runs inside a
// Web Worker (normal case) or on the page (fallback).
//
// Why a worker: every batch is stamped with its arrival time, and that stamp feeds the
// camera / IMU clock alignment. On the page, a pose-tracking pass can hold the main thread for
// tens of milliseconds, which would delay the stamp by that much. The worker is never blocked
// by the page.

import type { SamplesEvent, StreamSummary } from "./relay";

export type LiveStatus = "connecting" | "open" | "closed" | "refused";

export type LiveEvent =
  | { type: "status"; status: LiveStatus }
  | { type: "samples"; arrival: number; data: SamplesEvent }
  | { type: "stats"; data: StreamSummary };

/** Host clock, valid in a window and in a worker (the HR-Time spec makes the two comparable). */
const now = () => performance.timeOrigin + performance.now();

/** Opens the stream and keeps it open. Returns a function that closes it for good. */
export function runLive(url: string, emit: (e: LiveEvent) => void): () => void {
  let ws: WebSocket | null = null;
  let stopped = false;
  let delay = 500;
  let ping: ReturnType<typeof setInterval> | undefined;
  let retry: ReturnType<typeof setTimeout> | undefined;

  const connect = () => {
    emit({ type: "status", status: "connecting" });
    ws = new WebSocket(url);
    ws.onopen = () => {
      delay = 500;
      emit({ type: "status", status: "open" });
      ping = setInterval(() => ws?.readyState === WebSocket.OPEN && ws.send("ping"), 20000);
    };
    ws.onmessage = (m) => {
      const arrival = now();                       // first thing: stamp the arrival
      const msg = JSON.parse(m.data);
      if (msg.event === "samples") emit({ type: "samples", arrival, data: msg });
      else if (msg.event === "stats") emit({ type: "stats", data: msg.data });
    };
    ws.onclose = (ev) => {
      clearInterval(ping);
      if (stopped) return;
      if (ev.code === 4401) { emit({ type: "status", status: "refused" }); return; }
      emit({ type: "status", status: "closed" });
      retry = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 10000);
    };
  };
  connect();
  return () => {
    stopped = true;
    clearTimeout(retry);
    clearInterval(ping);
    ws?.close();
  };
}

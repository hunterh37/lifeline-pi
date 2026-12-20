// Web Worker that owns the live relay WebSocket. See liveSocket.ts for why.
import { runLive, type LiveEvent } from "./liveSocket";

let stop: (() => void) | null = null;
const post = (e: LiveEvent) => (self as unknown as { postMessage(m: unknown): void }).postMessage(e);

self.onmessage = (m: MessageEvent<{ cmd: "open"; url: string } | { cmd: "close" }>) => {
  stop?.();
  stop = null;
  if (m.data.cmd === "open") stop = runLive(m.data.url, post);
  else self.close();
};

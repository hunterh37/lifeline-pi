import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import CameraPanel, { type CameraHandle } from "./camera/CameraPanel";
import type { ObfuscationMode } from "./camera/obfuscate";
import { restMagnitude, type RestResult } from "./gravity";
import LivePlot from "./LivePlot";
import { overall, qcChecks, type Level } from "./qc";
import {
  fetchDevices, loadConfig, saveConfig, subscribe,
  type LiveStatus, type RelayConfig, type StreamSummary,
} from "./relay";
import { SeriesBuffer } from "./series";
import { SessionRecorder } from "./session/recorder";
import SessionPanel from "./session/SessionPanel";

const ICON: Record<Level, string> = { ok: "✓", warn: "!", fail: "✕", info: "i" };
const WORD: Record<Level, string> = { ok: "OK", warn: "Check", fail: "Problem", info: "Info" };

function Settings({ cfg, onSave }: { cfg: RelayConfig; onSave: (c: RelayConfig) => void }) {
  const [url, setUrl] = useState(cfg.url);
  const [token, setToken] = useState(cfg.token);
  return (
    <form className="settings" onSubmit={(e) => { e.preventDefault(); onSave({ url: url.trim(), token: token.trim() }); }}>
      <label>Relay <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://relay.example.com" size={32} /></label>
      <label>Token <input value={token} onChange={(e) => setToken(e.target.value)} type="password" placeholder="optional" size={12} /></label>
      <button type="submit" className="primary">Connect</button>
    </form>
  );
}

/** "45 s", "4 min", "2 h": rough age for the not-sending notice. */
function ago(seconds: number): string {
  if (seconds < 90) return `${Math.round(seconds)} s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  return `${Math.round(seconds / 3600)} h`;
}

function QcPanel({ s, rest }: { s: StreamSummary | null; rest: RestResult | null }) {
  if (!s) return <section className="card qc"><h3>Data quality</h3><p className="muted">Waiting for stats…</p></section>;
  const checks = qcChecks(s, s.live ? rest : null);
  const all = overall(checks);
  return (
    <section className="card qc">
      <h3>
        Data quality <span className={`badge ${all}`}>{ICON[all]} {WORD[all]}</span>
      </h3>
      <p className="muted small">
        {s.imu} · {s.timing === "fifo" ? "sensor FIFO (timestamps reconstructed)" : "polled (timestamps = read time)"} ·
        rolling {s.qc.window_s} s window · {s.samples.toLocaleString()} samples total, {s.lost_samples} lost
      </p>
      <table>
        <tbody>
          {checks.map((c) => (
            <tr key={c.label} title={c.why}>
              <td><span className={`badge ${c.level}`} aria-label={WORD[c.level]}>{ICON[c.level]}</span></td>
              <td>{c.label}</td>
              <td className="num">{c.value}</td>
              <td className="muted small">{c.why}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export default function App() {
  const [cfg, setCfg] = useState<RelayConfig>(loadConfig);
  const [devices, setDevices] = useState<StreamSummary[]>([]);
  const [listError, setListError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [stats, setStats] = useState<StreamSummary | null>(null);
  const [status, setStatus] = useState<LiveStatus>("closed");
  const [windowS, setWindowS] = useState(10);
  const [paused, setPaused] = useState(false);
  const buffer = useMemo(() => new SeriesBuffer(100 * 60), [selected]);
  const camera = useRef<CameraHandle>(null);
  const [camMode, setCamMode] = useState<ObfuscationMode>("pixelated");
  const [camRunning, setCamRunning] = useState(false);
  const [recording, setRecording] = useState(false);
  const recorder = useMemo(() => new SessionRecorder(), []);
  const [rest, setRest] = useState<RestResult | null>(null);
  const onPose = useCallback((t: number, lm: Float32Array | null) => recorder.addPose(t, lm), [recorder]);

  useEffect(() => {
    let alive = true;
    const poll = async () => {
      try {
        const d = await fetchDevices(cfg);
        if (!alive) return;
        setDevices(d);
        setListError(null);
        setSelected((cur) => cur ?? d.find((x) => x.live)?.device_id ?? d[0]?.device_id ?? null);
      } catch (e) {
        if (alive) setListError(e instanceof Error ? e.message : String(e));
      }
    };
    poll();
    const id = window.setInterval(poll, 2000);
    return () => { alive = false; window.clearInterval(id); };
  }, [cfg]);

  useEffect(() => {
    if (!selected) return;
    setStats(null);
    return subscribe(cfg, selected, {
      onSamples: (e, arrival) => { buffer.push(e); recorder.addSamples(e, arrival); },
      onStats: setStats,
      onStatus: setStatus,
    });
  }, [cfg, selected, buffer, recorder]);

  // Gravity check on the last 5 s of the live signal, once a second.
  useEffect(() => {
    setRest(null);
    const id = window.setInterval(() => {
      const [, amag] = buffer.window(5, ["amag"]);
      setRest(restMagnitude(amag.map((v) => (v === null ? NaN : v))));
    }, 1000);
    return () => window.clearInterval(id);
  }, [buffer]);

  // The polled device list is the relay's current word on whether a device is sending. The
  // WebSocket only brings statistics while batches arrive, so on its own it would keep saying
  // "live" after a device went quiet.
  const polled = devices.find((d) => d.device_id === selected) ?? null;
  const wsStats = stats && stats.device_id === selected ? stats : null;
  const shown = polled && !polled.live ? polled : wsStats ?? polled;
  const quietFor = polled && !polled.live && polled.last_recv ? Math.max(0, Date.now() / 1000 - polled.last_recv) : null;

  return (
    <div className="app viz-root">
      <header>
        <div className="brand">
          <img src="/favicon.svg" alt="" />
          <div>
            <h1>EchoStep</h1>
            <span className="brand-sub">Research Studio</span>
          </div>
        </div>
        <Settings cfg={cfg} onSave={(c) => { saveConfig(c); setCfg(c); setSelected(null); }} />
      </header>
      <div className="layout">
        <aside className="card">
          <h3>Devices</h3>
          {listError && <p className="error">✕ {listError}</p>}
          {!listError && devices.length === 0 && <p className="muted small">No device has streamed to this relay yet.</p>}
          <ul className="devices">
            {devices.map((d) => (
              <li key={d.device_id}>
                <button className={d.device_id === selected ? "active" : ""} onClick={() => setSelected(d.device_id)}
                  disabled={recording && d.device_id !== selected} title={recording ? "Stop the recording to switch device" : ""}>
                  <span className={`dot ${d.live ? "ok" : "off"}`} aria-hidden /> {d.device_id}
                  <span className="muted small"> {d.live ? "live" : "idle"} · {d.imu}</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>
        <main>
          <div className="toolbar">
            <span className="muted small">
              {selected ? `${selected} · stream ${status}` : "Pick a device"}
              {status === "refused" && " (token rejected)"}
            </span>
            <span className="spacer" />
            <label className="small">Window{" "}
              <select value={windowS} onChange={(e) => setWindowS(Number(e.target.value))}>
                {[5, 10, 30, 60].map((w) => <option key={w} value={w}>{w} s</option>)}
              </select>
            </label>
            <button onClick={() => setPaused((p) => !p)}>{paused ? "Resume" : "Pause"}</button>
          </div>
          {listError && (
            <div className="notice" role="status">
              <strong>The relay cannot be reached.</strong>
              <span className="small">{listError}. Its address changes when the tunnel restarts: check RELAY.md in the repo and paste the new link in the header.</span>
            </div>
          )}
          {!listError && polled && !polled.live && (
            <div className="notice" role="status">
              <strong>{polled.device_id} is not sending.</strong>
              <span className="small">
                {polled.last_recv
                  ? `Last data reached the relay at ${new Date(polled.last_recv * 1000).toLocaleTimeString()} (about ${ago(quietFor ?? 0)} ago).`
                  : "The relay has not received data from it."}
                {" "}The relay itself is reachable, so check the device: power and its Wi-Fi link. The plots below are frozen at the last data.
              </span>
            </div>
          )}
          <div className="session-row">
            <CameraPanel ref={camera} mode={camMode} onMode={setCamMode} onPose={onPose} onRunning={setCamRunning} locked={recording} />
            <SessionPanel recorder={recorder} camera={camera} cameraRunning={camRunning} onRecording={setRecording}
              device={shown} />
          </div>
          {selected && (
            <>
              <LivePlot key={`a-${selected}`} title="Acceleration" unit="g" buffer={buffer} windowS={windowS} paused={paused}
                series={[
                  { ch: "ax", label: "x", colorVar: "--series-1" },
                  { ch: "ay", label: "y", colorVar: "--series-2" },
                  { ch: "az", label: "z", colorVar: "--series-3" },
                  { ch: "amag", label: "|a|", colorVar: "--text-primary", width: 2 },
                ]} />
              <LivePlot key={`g-${selected}`} title="Angular rate" unit="°/s" buffer={buffer} windowS={windowS} paused={paused}
                series={[
                  { ch: "gx", label: "x", colorVar: "--series-1" },
                  { ch: "gy", label: "y", colorVar: "--series-2" },
                  { ch: "gz", label: "z", colorVar: "--series-3" },
                ]} />
              <QcPanel s={shown} rest={rest} />
              <p className="muted small">
                Gaps in the lines are lost samples, not zero values. Time axis is the device clock, newest sample at 0.
              </p>
            </>
          )}
        </main>
      </div>
    </div>
  );
}

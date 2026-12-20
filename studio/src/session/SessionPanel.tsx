import { useEffect, useRef, useState, type RefObject } from "react";
import type { CameraHandle } from "../camera/CameraPanel";
import { overall, type Check, type Level } from "../qc";
import type { StreamSummary } from "../relay";
import { hostNow } from "../time";
import { STUDIO_VERSION } from "../version";
import { bundleFiles, zipBundle } from "./bundle";
import { GROUP_NAME, LABELS, labelById, labelByKey, type LabelGroup } from "./labels";
import {
  FORM_FACTORS, sanitizeCode, type FormFactor, type LiveCounters, type SessionData, type SessionRecorder, type VideoInfo,
} from "./recorder";
import { sessionChecks } from "./sessionQc";

const ICON: Record<Level, string> = { ok: "✓", warn: "!", fail: "✕", info: "i" };
const WORD: Record<Level, string> = { ok: "OK", warn: "Check", fail: "Problem", info: "Info" };
const GROUPS: LabelGroup[] = ["activity", "fall", "device_only"];
/** After Stop, keep accepting IMU batches this long: they were in flight when Stop was pressed. */
const DRAIN_MS = 1000;
const VIDEO_TYPES = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];

interface Props {
  recorder: SessionRecorder;
  device: StreamSummary | null;
  camera: RefObject<CameraHandle | null>;
  cameraRunning: boolean;
  onRecording: (recording: boolean) => void;
}

interface Result { data: SessionData; checks: Check[]; zip: Uint8Array; name: string }

function download(name: string, bytes: Uint8Array) {
  const url = URL.createObjectURL(new Blob([bytes as BlobPart], { type: "application/zip" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 30000);
}

/** Host time at which the browser registered a key press or click. Unlike "now" inside the
 *  handler, it is not delayed when the page is busy with pose tracking. */
const eventTime = (e: { timeStamp: number }) => performance.timeOrigin + e.timeStamp;

const clock = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

export default function SessionPanel({ recorder, device, camera, cameraRunning, onRecording }: Props) {
  const [participant, setParticipant] = useState("");
  const [formFactor, setFormFactor] = useState<FormFactor>("pendant");
  const [placement, setPlacement] = useState("");
  const [notes, setNotes] = useState("");
  const [saveVideo, setSaveVideo] = useState(true);
  const [live, setLive] = useState<LiveCounters>(() => recorder.live(hostNow()));
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const video = useRef<{ rec: MediaRecorder; chunks: Blob[]; start: number; mime: string } | null>(null);

  const recording = live.state === "recording";
  const busy = live.state !== "idle";
  const code = sanitizeCode(participant);
  const deviceLive = !!device?.live;
  const canStart = !busy && code.length > 0 && (deviceLive || cameraRunning);

  useEffect(() => {
    const id = window.setInterval(() => setLive(recorder.live(hostNow())), 250);
    return () => window.clearInterval(id);
  }, [recorder]);

  useEffect(() => {
    if (!recording) return;
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const now = eventTime(e);
      if (e.key === "0" || e.key === "Escape") recorder.setLabel(null, now);
      else if (e.key.toLowerCase() === "m") recorder.addMarker("sync", now);
      else {
        const def = labelByKey(e.key);
        if (!def) return;
        recorder.setLabel(def.id, now);
      }
      e.preventDefault();
      setLive(recorder.live(now));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [recording, recorder]);

  const begin = (e: { timeStamp: number }) => {
    setError(null);
    setResult(null);
    const cam = cameraRunning ? camera.current?.info() ?? null : null;
    const dev = device && deviceLive
      ? { device_id: device.device_id, imu: device.imu, timing: device.timing, accel_range_g: device.accel_range_g, gyro_range_dps: device.gyro_range_dps }
      : null;
    recorder.start({ participant: code, form_factor: formFactor, placement: placement.trim(), notes: notes.trim() }, dev, cam, eventTime(e));
    video.current = null;
    const canvas = camera.current?.canvas();
    if (cam && saveVideo && canvas && typeof MediaRecorder !== "undefined") {
      const mime = VIDEO_TYPES.find((t) => MediaRecorder.isTypeSupported(t));
      if (mime) {
        // Recorded from the obfuscated canvas: the raw camera stream is never handed to a recorder.
        const rec = new MediaRecorder(canvas.captureStream(30), { mimeType: mime, videoBitsPerSecond: 800_000 });
        const v = { rec, chunks: [] as Blob[], start: hostNow(), mime };
        rec.ondataavailable = (e) => { if (e.data.size) v.chunks.push(e.data); };
        rec.onstart = () => { v.start = hostNow(); };
        rec.start(1000);
        video.current = v;
      }
    }
    onRecording(true);
    setLive(recorder.live(hostNow()));
  };

  const end = async (e: { timeStamp: number }) => {
    recorder.beginStop(eventTime(e));
    setLive(recorder.live(hostNow()));
    try {
      const v = video.current;
      const stopped = v
        ? new Promise<Blob>((resolve) => { v.rec.onstop = () => resolve(new Blob(v.chunks, { type: v.mime })); v.rec.stop(); })
        : Promise.resolve(null);
      const [blob] = await Promise.all([stopped, new Promise((r) => window.setTimeout(r, DRAIN_MS))]);
      const bytes = blob ? new Uint8Array(await blob.arrayBuffer()) : undefined;
      const info: VideoInfo | null = v && bytes ? { file: "video.webm", mime: v.mime, start_host_ms: v.start, bytes: bytes.length } : null;
      const data = recorder.finish(info);
      const zip = zipBundle(data.session_id, bundleFiles(data, STUDIO_VERSION, bytes));
      const name = `${data.session_id}.zip`;
      setResult({ data, checks: sessionChecks(data), zip, name });
      download(name, zip);
    } catch (e) {
      setError(`Saving failed: ${e instanceof Error ? e.message : String(e)}`);
    } finally {
      video.current = null;
      onRecording(false);
      setLive(recorder.live(hostNow()));
    }
  };

  const pick = (id: string | null, e: { timeStamp: number }) => {
    recorder.setLabel(id, eventTime(e));
    setLive(recorder.live(hostNow()));
  };

  const all = result ? overall(result.checks) : null;

  return (
    <section className="card session">
      <h3>
        Record a session
        {busy && <span className="rec"><span className="rec-dot" aria-hidden /> {recording ? "REC" : "Saving…"} {clock(live.elapsed_s)}</span>}
        <span className="spacer" />
        {recording
          ? <button className="primary stop" onClick={end}>Stop and save</button>
          : <button className="primary" onClick={begin} disabled={!canStart}>Start recording</button>}
      </h3>

      <div className="session-form">
        <label>Participant code
          <input value={participant} onChange={(e) => setParticipant(e.target.value)} placeholder="P01" size={8} disabled={busy} />
        </label>
        <label>Form factor
          <select value={formFactor} onChange={(e) => setFormFactor(e.target.value as FormFactor)} disabled={busy}>
            {FORM_FACTORS.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label className="grow">Placement
          <input value={placement} onChange={(e) => setPlacement(e.target.value)} placeholder="e.g. lanyard, mid-chest" disabled={busy} />
        </label>
        <label className="grow">Notes
          <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="optional" disabled={busy} />
        </label>
        <label className="check">
          <input type="checkbox" checked={saveVideo} onChange={(e) => setSaveVideo(e.target.checked)} disabled={busy} /> Save the obfuscated video
        </label>
      </div>
      <p className="muted small">
        Use a code, never a name.{" "}
        {!busy && (
          <>
            IMU: {device ? (deviceLive ? `${device.device_id} is streaming` : `${device.device_id} is not streaming`) : "no device selected"}.{" "}
            Camera: {cameraRunning ? "on" : "off"}.
            {!canStart && code.length === 0 && " Enter a participant code to start."}
            {!canStart && code.length > 0 && " Start the camera or pick a streaming device first."}
          </>
        )}
        {busy && `${live.imu_samples.toLocaleString()} IMU samples, ${live.lost_samples} lost · ${live.frames} camera frames, pose found in ${live.frames ? ((100 * live.pose_found) / live.frames).toFixed(0) : 0} % · ${live.labels} label(s), ${live.markers} marker(s)`}
      </p>
      {error && <p className="error small">✕ {error}</p>}

      <div className={`labels ${recording ? "" : "disabled"}`}>
        {GROUPS.map((g) => (
          <div key={g} className="label-group">
            <div className="muted small">{GROUP_NAME[g]}</div>
            <div className="label-buttons">
              {LABELS.filter((l) => l.group === g).map((l) => (
                <button key={l.id} disabled={!recording} title={l.hint} aria-pressed={live.label === l.id}
                  className={`label ${g} ${live.label === l.id ? "active" : ""}`} onClick={(e) => pick(l.id, e)}>
                  <kbd>{l.key.toUpperCase()}</kbd> {l.name}
                </button>
              ))}
            </div>
          </div>
        ))}
        <div className="label-buttons">
          <button disabled={!recording} onClick={(e) => pick(null, e)}><kbd>0</kbd> No label</button>
          <button disabled={!recording} title="Press at a sync gesture, e.g. three firm taps on the device in view of the camera"
            onClick={(e) => { recorder.addMarker("sync", eventTime(e)); setLive(recorder.live(hostNow())); }}><kbd>M</kbd> Sync mark</button>
          <span className="muted small">
            {recording ? `Now: ${live.label ? labelById(live.label)?.name : "no label"}` : "Label buttons work while recording."}
          </span>
        </div>
      </div>

      {result && all && (
        <div className="qc session-result">
          <h3>Recording quality <span className={`badge ${all}`}>{ICON[all]} {WORD[all]}</span>
            <span className="spacer" />
            <button onClick={() => download(result.name, result.zip)}>Save bundle again</button>
          </h3>
          <p className="muted small">
            {result.name} · {(result.zip.length / 1e6).toFixed(2)} MB · saved to your downloads folder ·
            {" "}{result.data.video ? "obfuscated video included" : "no video"}
          </p>
          <table>
            <tbody>
              {result.checks.map((c) => (
                <tr key={c.label}>
                  <td><span className={`badge ${c.level}`} aria-label={WORD[c.level]}>{ICON[c.level]}</span></td>
                  <td>{c.label}</td>
                  <td className="num">{c.value}</td>
                  <td className="muted small">{c.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import { drawObfuscated, GRID_COLS, LM_STRIDE, N_LANDMARKS, type ObfuscationMode } from "./obfuscate";
import { loadPose, POSE_MODEL, type Delegate, type PoseEngine } from "./pose";
import type { CameraInfo } from "./types";

export interface CameraHandle {
  /** The obfuscated canvas: the only picture that may be shown or recorded. */
  canvas(): HTMLCanvasElement | null;
  info(): CameraInfo | null;
}

interface Props {
  mode: ObfuscationMode;
  onMode: (m: ObfuscationMode) => void;
  /** Called for every camera frame with the host time and the landmarks (null: no pose found). */
  onPose: (tHostMs: number, lm: Float32Array | null) => void;
  onRunning: (running: boolean) => void;
  /** While a recording runs, the camera cannot be stopped and the mode cannot change. */
  locked: boolean;
}

interface Live { fps: number; found: number; vis: number }

const ENGINE_KEY = "lifeline.studio.pose";

const CameraPanel = forwardRef<CameraHandle, Props>(function CameraPanel({ mode, onMode, onPose, onRunning, locked }, ref) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<"off" | "starting" | "on">("off");
  const [error, setError] = useState<string | null>(null);
  const [poseState, setPoseState] = useState<"idle" | "loading" | "ready" | "failed">("idle");
  const [live, setLive] = useState<Live | null>(null);
  const [delegate, setDelegate] = useState<string | null>(null);
  const [prefer, setPrefer] = useState<Delegate>(() => (localStorage.getItem(ENGINE_KEY) === "CPU" ? "CPU" : "GPU"));
  const loadToken = useRef(0);
  const run = useRef<{ stop: () => void } | null>(null);
  const engine = useRef<PoseEngine | null>(null);
  const info = useRef<CameraInfo | null>(null);
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const onPoseRef = useRef(onPose);
  onPoseRef.current = onPose;

  useImperativeHandle(ref, () => ({
    canvas: () => canvasRef.current,
    info: () => (info.current ? { ...info.current, mode: modeRef.current, pose_delegate: engine.current?.delegate ?? null } : null),
  }), []);

  /** (Re)loads the pose model on the chosen engine. Until it is ready no pose is found, so the
   *  view stays on the coarse no-pose grid. */
  const loadEngine = useCallback((d: Delegate) => {
    const token = ++loadToken.current;
    engine.current?.close();
    engine.current = null;
    setDelegate(null);
    setPoseState("loading");
    loadPose(d).then((e) => {
      if (token !== loadToken.current) { e.close(); return; }
      engine.current = e;
      setDelegate(e.delegate);
      setPoseState("ready");
    }).catch((e) => { console.error(e); if (token === loadToken.current) setPoseState("failed"); });
  }, []);

  const stop = useCallback(() => {
    run.current?.stop();
    run.current = null;
    info.current = null;
    setState("off");
    setLive(null);
    onRunning(false);
    const c = canvasRef.current;
    c?.getContext("2d")?.clearRect(0, 0, c.width, c.height);
  }, [onRunning]);

  const start = useCallback(async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This page cannot use a camera. Open the Studio from http://localhost or an https address.");
      return;
    }
    setState("starting");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: false,          // sound is never requested
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } },
      });
    } catch (e) {
      setState("off");
      const name = e instanceof DOMException ? e.name : "";
      setError(name === "NotAllowedError" ? "Camera permission was refused in the browser."
        : name === "NotFoundError" ? "No camera found on this computer."
        : `Camera could not start: ${e instanceof Error ? e.message : String(e)}`);
      return;
    }
    // The raw picture lives only in this element. It is never attached to the page.
    const video = document.createElement("video");
    video.muted = true;
    video.playsInline = true;
    video.srcObject = stream;
    await video.play();
    const canvas = canvasRef.current!;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const out = canvas.getContext("2d")!;
    const tiny = document.createElement("canvas");
    info.current = {
      width: canvas.width, height: canvas.height, mode: modeRef.current, grid_cols: GRID_COLS,
      pose_model: POSE_MODEL, pose_delegate: null, time_source: "callback",
    };

    if (!engine.current) loadEngine(prefer);

    let alive = true, handle = 0;
    const hasRvfc = "requestVideoFrameCallback" in HTMLVideoElement.prototype;
    let frames = 0, found = 0, visSum = 0, windowStart = performance.now();
    const step = (now: number, meta?: VideoFrameCallbackMetadata) => {
      if (!alive) return;
      schedule();
      if (video.readyState < 2) return;
      const capture = meta?.captureTime;
      if (info.current) info.current.time_source = capture !== undefined ? "capture" : "callback";
      const tHost = performance.timeOrigin + (capture ?? now);
      const lm = engine.current ? engine.current.detect(video, now) : null;
      drawObfuscated(out, tiny, video, lm, modeRef.current);
      onPoseRef.current(tHost, lm);
      frames++;
      if (lm) {
        found++;
        let v = 0;
        for (let i = 11; i < N_LANDMARKS; i++) v += lm[i * LM_STRIDE + 3];
        visSum += v / (N_LANDMARKS - 11);
      }
      if (now - windowStart >= 1000) {
        setLive({ fps: (frames * 1000) / (now - windowStart), found: frames ? found / frames : 0, vis: found ? visSum / found : 0 });
        if (engine.current) setDelegate(engine.current.delegate);
        frames = found = 0; visSum = 0; windowStart = now;
      }
    };
    const schedule = () => {
      handle = hasRvfc ? video.requestVideoFrameCallback(step) : requestAnimationFrame((t) => step(t));
    };
    schedule();
    run.current = {
      stop: () => {
        alive = false;
        if (hasRvfc) video.cancelVideoFrameCallback(handle); else cancelAnimationFrame(handle);
        stream.getTracks().forEach((t) => t.stop());
        video.srcObject = null;
      },
    };
    setState("on");
    onRunning(true);
  }, [onRunning, loadEngine, prefer]);

  useEffect(() => () => { run.current?.stop(); engine.current?.close(); engine.current = null; }, []);

  return (
    <section className="card camera">
      <h3>
        Camera <span className="muted small">obfuscated view only</span>
        <span className="spacer" />
        {state === "on"
          ? <button onClick={stop} disabled={locked} title={locked ? "Stop the recording first" : ""}>Stop camera</button>
          : <button onClick={start} disabled={state === "starting"}>{state === "starting" ? "Starting…" : "Start camera"}</button>}
      </h3>
      <div className="camera-view">
        <canvas ref={canvasRef} width={640} height={480} aria-label="Obfuscated camera view" />
        {state !== "on" && <div className="camera-off muted">Camera is off</div>}
      </div>
      {error && <p className="error small">✕ {error}</p>}
      <div className="camera-controls small">
        <label>View{" "}
          <select value={mode} onChange={(e) => onMode(e.target.value as ObfuscationMode)} disabled={locked}>
            <option value="pixelated">Pixelated, head covered</option>
            <option value="skeleton">Skeleton only (no camera pixels)</option>
          </select>
        </label>
        <label>Pose engine{" "}
          <select value={prefer} disabled={locked} onChange={(e) => {
            const d = e.target.value as Delegate;
            setPrefer(d);
            localStorage.setItem(ENGINE_KEY, d);
            if (state === "on") loadEngine(d);
          }}>
            <option value="GPU">GPU</option>
            <option value="CPU">CPU</option>
          </select>
        </label>
        <span className="muted">
          {state === "on" && live && `${live.fps.toFixed(0)} fps · pose found ${(live.found * 100).toFixed(0)} %`}
          {state === "on" && poseState === "loading" && " · loading pose model…"}
          {state === "on" && poseState === "failed" && " · pose model failed to load"}
          {state === "on" && poseState === "ready" && delegate && ` · pose on ${delegate}`}
        </span>
      </div>
      <p className="muted small">
        The raw camera picture stays in this tab's memory. It is never displayed, recorded or sent anywhere, and no
        sound is captured. Keep one person in view: only the tracked person's head gets the solid cover.
      </p>
    </section>
  );
});

export default CameraPanel;

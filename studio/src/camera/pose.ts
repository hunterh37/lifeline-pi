// Pose tracking with MediaPipe Pose Landmarker, running entirely in this browser tab (WebAssembly,
// optional GPU). Model and runtime are served from the Studio itself (public/models and
// public/mediapipe), so no frame and no request leaves the computer.

import { FilesetResolver, PoseLandmarker } from "@mediapipe/tasks-vision";
import { LM_STRIDE, N_LANDMARKS } from "./obfuscate";

export const POSE_MODEL = "pose_landmarker_full";   // MediaPipe BlazePose GHUM "full", float16
export type Delegate = "GPU" | "CPU";

const base = import.meta.env.BASE_URL;

export class PoseEngine {
  private task: PoseLandmarker;
  delegate: Delegate;
  private fellBack = false;
  private lastTs = -1;
  errors = 0;

  constructor(task: PoseLandmarker, delegate: Delegate) {
    this.task = task;
    this.delegate = delegate;
  }

  /** Landmarks of the most prominent person as a flat array (33 x [x, y, z, visibility], x and y
   *  as fractions of the frame), or null when no person was found. */
  detect(frame: HTMLVideoElement, nowMs: number): Float32Array | null {
    const ts = nowMs <= this.lastTs ? this.lastTs + 1 : nowMs;   // MediaPipe needs increasing stamps
    this.lastTs = ts;
    let res;
    try {
      res = this.task.detectForVideo(frame, ts);
    } catch (e) {
      this.errors++;
      if (this.delegate === "GPU" && !this.fellBack) {
        this.fellBack = true;
        console.warn("Pose: GPU delegate failed, switching to CPU", e);
        create("CPU").then((t) => { this.task.close(); this.task = t; this.delegate = "CPU"; }).catch(console.error);
      }
      return null;
    }
    const p = res.landmarks?.[0];
    if (!p || p.length < N_LANDMARKS) return null;
    const out = new Float32Array(N_LANDMARKS * LM_STRIDE);
    for (let i = 0; i < N_LANDMARKS; i++) {
      out[i * LM_STRIDE] = p[i].x;
      out[i * LM_STRIDE + 1] = p[i].y;
      out[i * LM_STRIDE + 2] = p[i].z;
      out[i * LM_STRIDE + 3] = p[i].visibility ?? 0;
    }
    return out;
  }

  close() {
    this.task.close();
  }
}

async function create(delegate: Delegate): Promise<PoseLandmarker> {
  const fileset = await FilesetResolver.forVisionTasks(`${base}mediapipe/wasm`);
  return PoseLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: `${base}models/${POSE_MODEL}.task`, delegate },
    runningMode: "VIDEO",
    numPoses: 1,
  });
}

/** Loads the pose model; tries the GPU first and falls back to the CPU. */
export async function loadPose(prefer: Delegate = "GPU"): Promise<PoseEngine> {
  if (prefer === "GPU") {
    try {
      return new PoseEngine(await create("GPU"), "GPU");
    } catch (e) {
      console.warn("Pose: GPU delegate unavailable, using CPU", e);
    }
  }
  return new PoseEngine(await create("CPU"), "CPU");
}

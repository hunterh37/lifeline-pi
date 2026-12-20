// Session recorder: collects the IMU stream, the camera pose track, live labels and markers on
// the Studio host clock. Pure data handling (no DOM), so it is unit-tested.

import type { CameraInfo } from "../camera/types";
import type { SamplesEvent } from "../relay";
import { ClockSync, type ClockEstimate } from "./clock";

export type FormFactor = "pendant" | "wrist" | "shoe" | "other";
export const FORM_FACTORS: FormFactor[] = ["pendant", "wrist", "shoe", "other"];

export interface SessionMeta {
  /** De-identified participant code such as P01. Never a name. */
  participant: string;
  form_factor: FormFactor;
  /** Where and how the device is worn, free text (e.g. "lanyard, mid-chest"). */
  placement: string;
  notes: string;
}

export interface DeviceInfo {
  device_id: string;
  imu: string;
  timing: string;
  accel_range_g: number;
  gyro_range_dps: number;
}

export interface ImuTrack {
  idx: number[];
  t_us: number[];
  /** Device-clock segment: goes up by one each time the device restarted during the recording. */
  seg: number[];
  /** Device time mapped to the host clock (epoch ms); filled in when the recording stops. */
  t_host_ms: number[];
  ax: number[]; ay: number[]; az: number[];
  gx: number[]; gy: number[]; gz: number[];
}

export interface BatchRow {
  arrival_host_ms: number;
  relay_recv_s: number;
  n: number;
  first_idx: number;
  last_idx: number;
  last_t_us: number;
  seg: number;
}

export interface PoseTrack {
  t_host_ms: number[];
  /** Flat landmark array per frame (33 x [x, y, z, visibility]) or null when no pose was found. */
  lm: (Float32Array | null)[];
}

export interface LabelSegment {
  label: string;
  t_start_host_ms: number;
  t_end_host_ms: number;
  /** "live": clicked during the recording, so the edges carry the operator's reaction time. */
  source: "live";
}

export interface Marker {
  t_host_ms: number;
  kind: "sync" | "note";
  note: string;
}

export interface VideoInfo {
  file: string;
  mime: string;
  /** Host time at which the video recorder started: video time 0. */
  start_host_ms: number;
  bytes: number;
}

export interface SessionData {
  session_id: string;
  meta: SessionMeta;
  device: DeviceInfo | null;
  camera: CameraInfo | null;
  t_start_host_ms: number;
  t_stop_host_ms: number;
  imu: ImuTrack;
  batches: BatchRow[];
  clocks: ClockEstimate[];
  lost_samples: number;
  duplicate_samples: number;
  device_restarts: number;
  pose: PoseTrack;
  labels: LabelSegment[];
  markers: Marker[];
  video: VideoInfo | null;
}

export interface LiveCounters {
  state: RecorderState;
  elapsed_s: number;
  imu_samples: number;
  lost_samples: number;
  frames: number;
  pose_found: number;
  label: string | null;
  labels: number;
  markers: number;
}

export type RecorderState = "idle" | "recording" | "draining";

/** Keeps letters, digits, dash and underscore: a participant code, not a name. */
export function sanitizeCode(s: string): string {
  return s.trim().replace(/[^A-Za-z0-9_-]/g, "").slice(0, 24);
}

export function sessionId(meta: SessionMeta, startHostMs: number): string {
  const stamp = new Date(startHostMs).toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
  return `${sanitizeCode(meta.participant) || "unknown"}_${meta.form_factor}_${stamp}`;
}

const emptyImu = (): ImuTrack => ({ idx: [], t_us: [], seg: [], t_host_ms: [], ax: [], ay: [], az: [], gx: [], gy: [], gz: [] });

export class SessionRecorder {
  state: RecorderState = "idle";
  private meta: SessionMeta | null = null;
  private device: DeviceInfo | null = null;
  private camera: CameraInfo | null = null;
  private tStart = 0;
  private tStop = 0;
  private imu = emptyImu();
  private batches: BatchRow[] = [];
  private clocks: ClockSync[] = [];
  private lastIdx: number | null = null;
  private lastTus = 0;
  private lost = 0;
  private dupes = 0;
  private restarts = 0;
  private pose: PoseTrack = { t_host_ms: [], lm: [] };
  private poseFound = 0;
  private labels: LabelSegment[] = [];
  private open: { label: string; t: number } | null = null;
  private markers: Marker[] = [];

  start(meta: SessionMeta, device: DeviceInfo | null, camera: CameraInfo | null, nowHostMs: number) {
    if (this.state !== "idle") throw new Error("A recording is already running");
    this.meta = { ...meta, participant: sanitizeCode(meta.participant) };
    this.device = device;
    this.camera = camera;
    this.tStart = nowHostMs;
    this.tStop = 0;
    this.imu = emptyImu();
    this.batches = [];
    this.clocks = [new ClockSync()];
    this.lastIdx = null;
    this.lastTus = 0;
    this.lost = this.dupes = this.restarts = 0;
    this.pose = { t_host_ms: [], lm: [] };
    this.poseFound = 0;
    this.labels = [];
    this.open = null;
    this.markers = [];
    this.state = "recording";
  }

  /** One batch from the relay's live stream. Batches keep being accepted while draining, so the
   *  samples that were still in flight when Stop was pressed are not lost. */
  addSamples(e: SamplesEvent, arrivalHostMs: number) {
    if (this.state === "idle") return;
    if (this.device && e.device_id !== this.device.device_id) return;
    const n0 = this.imu.idx.length;
    for (let i = 0; i < e.idx.length; i++) {
      const idx = e.idx[i], tus = e.t_us[i];
      if (this.lastIdx !== null) {
        if (idx <= this.lastIdx) {
          if (tus < this.lastTus - 1e6) {            // device clock went back: it restarted
            this.restarts++;
            this.clocks.push(new ClockSync());
          } else {
            this.dupes++;                            // resent batch
            continue;
          }
        } else {
          this.lost += idx - this.lastIdx - 1;
        }
      }
      this.lastIdx = idx;
      this.lastTus = tus;
      const m = this.imu;
      m.idx.push(idx); m.t_us.push(tus); m.seg.push(this.clocks.length - 1);
      m.ax.push(e.ax[i]); m.ay.push(e.ay[i]); m.az.push(e.az[i]);
      m.gx.push(e.gx[i]); m.gy.push(e.gy[i]); m.gz.push(e.gz[i]);
    }
    const n = this.imu.idx.length - n0;
    if (!n) return;
    const seg = this.clocks.length - 1;
    this.clocks[seg].add(arrivalHostMs, this.lastTus);
    this.batches.push({
      arrival_host_ms: arrivalHostMs, relay_recv_s: e.recv, n,
      first_idx: this.imu.idx[n0], last_idx: this.lastIdx!, last_t_us: this.lastTus, seg,
    });
  }

  addPose(tHostMs: number, lm: Float32Array | null) {
    if (this.state !== "recording") return;
    this.pose.t_host_ms.push(tHostMs);
    this.pose.lm.push(lm);
    if (lm) this.poseFound++;
  }

  /** Starts a label at `nowHostMs` (ending the one that was running); null just ends it. */
  setLabel(label: string | null, nowHostMs: number) {
    if (this.state !== "recording") return;
    if (this.open) {
      if (this.open.label === label) return;
      this.labels.push({ label: this.open.label, t_start_host_ms: this.open.t, t_end_host_ms: nowHostMs, source: "live" });
      this.open = null;
    }
    if (label) this.open = { label, t: nowHostMs };
  }

  addMarker(kind: Marker["kind"], nowHostMs: number, note = "") {
    if (this.state !== "recording") return;
    this.markers.push({ t_host_ms: nowHostMs, kind, note });
  }

  /** Stop pressed: labels and camera end now, IMU batches in flight are still accepted until
   *  finish() is called. */
  beginStop(nowHostMs: number) {
    if (this.state !== "recording") return;
    this.setLabel(null, nowHostMs);
    this.tStop = nowHostMs;
    this.state = "draining";
  }

  finish(video: VideoInfo | null = null): SessionData {
    if (this.state !== "draining") throw new Error("finish() called before beginStop()");
    const m = this.imu;
    m.t_host_ms = m.t_us.map((t, i) => this.clocks[m.seg[i]].toHost(t));
    const data: SessionData = {
      session_id: sessionId(this.meta!, this.tStart),
      meta: this.meta!,
      device: this.device,
      camera: this.camera,
      t_start_host_ms: this.tStart,
      t_stop_host_ms: this.tStop,
      imu: m,
      batches: this.batches,
      clocks: this.clocks.map((c) => c.estimate()),
      lost_samples: this.lost,
      duplicate_samples: this.dupes,
      device_restarts: this.restarts,
      pose: this.pose,
      labels: this.labels,
      markers: this.markers,
      video,
    };
    this.state = "idle";
    return data;
  }

  live(nowHostMs: number): LiveCounters {
    return {
      state: this.state,
      elapsed_s: this.state === "idle" ? 0 : ((this.state === "draining" ? this.tStop : nowHostMs) - this.tStart) / 1000,
      imu_samples: this.imu.idx.length,
      lost_samples: this.lost,
      frames: this.pose.t_host_ms.length,
      pose_found: this.poseFound,
      label: this.open?.label ?? null,
      labels: this.labels.length + (this.open ? 1 : 0),
      markers: this.markers.length,
    };
  }
}

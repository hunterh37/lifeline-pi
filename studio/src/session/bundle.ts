// Turns a finished recording into the files of a session bundle and zips them.
//
//   session.json      who / what / when, clock alignment, QC report, file list
//   imu.csv           one row per IMU sample
//   imu_batches.csv   one row per network batch (raw material to redo the clock alignment)
//   pose.csv          one row per camera frame: 33 body landmarks
//   labels.csv        label segments
//   markers.csv       sync / note markers
//   video.webm        the OBFUSCATED video (optional)
//   README.txt        column descriptions

import { strToU8, zipSync, type Zippable } from "fflate";
import { LANDMARK_NAMES, LM_STRIDE, N_LANDMARKS } from "../camera/obfuscate";
import { overall } from "../qc";
import { LABELS, LABEL_SET_VERSION, labelById } from "./labels";
import type { SessionData } from "./recorder";
import { sessionChecks, sessionStats } from "./sessionQc";

export const SCHEMA = "lifeline.session/1";

const r = (v: number, digits: number) => (Number.isFinite(v) ? String(+v.toFixed(digits)) : "");

export function imuCsv(d: SessionData): string {
  const m = d.imu;
  const rows = ["idx,t_us,clock_segment,t_host_ms,ax_g,ay_g,az_g,gx_dps,gy_dps,gz_dps"];
  for (let i = 0; i < m.idx.length; i++)
    rows.push([m.idx[i], m.t_us[i], m.seg[i], r(m.t_host_ms[i], 3), r(m.ax[i], 5), r(m.ay[i], 5), r(m.az[i], 5),
      r(m.gx[i], 3), r(m.gy[i], 3), r(m.gz[i], 3)].join(","));
  return rows.join("\n") + "\n";
}

export function batchesCsv(d: SessionData): string {
  const rows = ["arrival_host_ms,relay_recv_s,n,first_idx,last_idx,last_t_us,clock_segment"];
  for (const b of d.batches)
    rows.push([r(b.arrival_host_ms, 3), r(b.relay_recv_s, 6), b.n, b.first_idx, b.last_idx, b.last_t_us, b.seg].join(","));
  return rows.join("\n") + "\n";
}

export function poseCsv(d: SessionData): string {
  const head = ["frame", "t_host_ms", "found"];
  for (const name of LANDMARK_NAMES) head.push(`${name}_x`, `${name}_y`, `${name}_z`, `${name}_v`);
  const rows = [head.join(",")];
  const blank = new Array(N_LANDMARKS * LM_STRIDE).fill("").join(",");
  for (let i = 0; i < d.pose.t_host_ms.length; i++) {
    const lm = d.pose.lm[i];
    const cells = lm ? Array.from(lm, (v) => r(v, 4)).join(",") : blank;
    rows.push(`${i},${r(d.pose.t_host_ms[i], 3)},${lm ? 1 : 0},${cells}`);
  }
  return rows.join("\n") + "\n";
}

export function labelsCsv(d: SessionData): string {
  const rows = ["label,group,target,device_worn,t_start_host_ms,t_end_host_ms,duration_s,source"];
  for (const s of d.labels) {
    const def = labelById(s.label);
    rows.push([s.label, def?.group ?? "", def?.target ?? "", def ? (def.worn ? 1 : 0) : "",
      r(s.t_start_host_ms, 3), r(s.t_end_host_ms, 3), r((s.t_end_host_ms - s.t_start_host_ms) / 1000, 3), s.source].join(","));
  }
  return rows.join("\n") + "\n";
}

const csvText = (s: string) => `"${s.replace(/"/g, '""')}"`;

export function markersCsv(d: SessionData): string {
  const rows = ["t_host_ms,kind,note"];
  for (const k of d.markers) rows.push([r(k.t_host_ms, 3), k.kind, csvText(k.note)].join(","));
  return rows.join("\n") + "\n";
}

export function sessionJson(d: SessionData, studioVersion: string): Record<string, unknown> {
  const stats = sessionStats(d);
  const checks = sessionChecks(d, stats);
  return {
    schema: SCHEMA,
    session_id: d.session_id,
    studio_version: studioVersion,
    participant: d.meta.participant,
    form_factor: d.meta.form_factor,
    placement: d.meta.placement,
    notes: d.meta.notes,
    started_utc: new Date(d.t_start_host_ms).toISOString(),
    t_start_host_ms: d.t_start_host_ms,
    t_stop_host_ms: d.t_stop_host_ms,
    duration_s: stats.duration_s,
    time_base: "t_host_ms columns are epoch milliseconds on the recording computer's clock",
    device: d.device,
    clock_alignment: {
      method: "min-delay",
      note: "host_ms = t_us / 1000 + offset_ms, per clock_segment. IMU times are late by the fastest batch's "
        + "network delay (not measurable here). No drift correction. Not verified by a sync event.",
      segments: d.clocks,
    },
    camera: d.camera && {
      ...d.camera,
      obfuscation: d.camera.mode === "skeleton" ? "skeleton only, no camera pixels" : "whole frame pixelated, tracked head covered",
      raw_video_saved: false,
      landmark_coordinates: "x, y: fraction of frame width / height (origin top left); z: MediaPipe relative depth; v: visibility 0-1",
    },
    video: d.video,
    label_set: { version: LABEL_SET_VERSION, labels: LABELS.map(({ id, group, target, worn }) => ({ id, group, target, worn })) },
    counts: { labels: d.labels.length, markers: d.markers.length },
    stats,
    qc: { overall: overall(checks), checks },
    files: ["session.json", "imu.csv", "imu_batches.csv", "pose.csv", "labels.csv", "markers.csv", "README.txt", ...(d.video ? [d.video.file] : [])],
  };
}

export const README = `Lifeline Research Studio session bundle (${SCHEMA})

All t_host_ms columns are epoch milliseconds on the recording computer's clock.

imu.csv          idx: device sample counter (a gap = lost samples, they are NOT filled in)
                 t_us: device clock, microseconds since boot
                 clock_segment: increases if the device restarted during the recording
                 t_host_ms: t_us mapped to the computer clock (see session.json clock_alignment)
                 ax_g ay_g az_g: acceleration in g;  gx_dps gy_dps gz_dps: angular rate in deg/s
                 The sample rate is close to but not exactly 100 Hz. Resample before training.
imu_batches.csv  one row per network batch: when it arrived, which samples it carried
pose.csv         one row per camera frame. found = 0: no person found, landmark cells empty.
                 <landmark>_x, _y: fraction of frame width / height, origin top left
                 <landmark>_z: MediaPipe relative depth;  <landmark>_v: visibility 0-1
labels.csv       label segments. source "live" = clicked during the recording, so both edges
                 carry the operator's reaction time. Time outside segments is unlabeled.
markers.csv      sync / note markers
video.webm       the obfuscated camera view (if saved). Video time 0 = session.json video.start_host_ms.
                 The raw camera picture is never saved.
session.json     metadata, clock alignment estimate and the quality report. Read qc first.
`;

export interface BundleFile { name: string; data: Uint8Array; compress: boolean }

export function bundleFiles(d: SessionData, studioVersion: string, video?: Uint8Array): BundleFile[] {
  const text = (name: string, s: string): BundleFile => ({ name, data: strToU8(s), compress: true });
  const files = [
    text("session.json", JSON.stringify(sessionJson(d, studioVersion), null, 2)),
    text("imu.csv", imuCsv(d)),
    text("imu_batches.csv", batchesCsv(d)),
    text("pose.csv", poseCsv(d)),
    text("labels.csv", labelsCsv(d)),
    text("markers.csv", markersCsv(d)),
    text("README.txt", README),
  ];
  if (video && d.video) files.push({ name: d.video.file, data: video, compress: false });
  return files;
}

/** One zip with a top-level folder named after the session. */
export function zipBundle(sessionId: string, files: BundleFile[]): Uint8Array {
  const tree: Zippable = {};
  for (const f of files) tree[`${sessionId}/${f.name}`] = [f.data, { level: f.compress ? 6 : 0 }];
  return zipSync(tree);
}

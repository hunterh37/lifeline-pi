// Quality report for one finished recording. Same pass / warn / fail vocabulary as the live QC
// panel. Thresholds are first-pass engineering choices, not standards.

import { LM_STRIDE, N_LANDMARKS } from "../camera/obfuscate";
import { restExplanation, restLevel, restMagnitude } from "../gravity";
import { overall, type Check, type Level } from "../qc";
import { labelById } from "./labels";
import type { SessionData } from "./recorder";

export const CLIP_FRACTION = 0.995;
const NOMINAL_HZ = 100;

export interface SessionStats {
  duration_s: number;
  imu_samples: number;
  imu_lost: number;
  imu_lost_pct: number | null;
  imu_rate_hz: number | null;
  imu_clipped: number;
  /** Median |a| (g) in the stillest second of the recording; null when no second was still. */
  imu_rest_g: number | null;
  imu_coverage_pct: number | null;
  device_restarts: number;
  duplicate_samples: number;
  camera_frames: number;
  camera_fps: number | null;
  camera_max_gap_ms: number | null;
  pose_found_pct: number | null;
  pose_mean_visibility: number | null;
  labeled_pct: number;
  labeled_s: Record<string, number>;
  fall_segments: number;
  device_only_segments: number;
  sync_markers: number;
}

export function sessionStats(d: SessionData): SessionStats {
  const dur = Math.max(0, (d.t_stop_host_ms - d.t_start_host_ms) / 1000);
  const m = d.imu;
  const n = m.idx.length;

  // rate on the device clock, per clock segment, counting lost samples as steps
  let steps = 0, spanUs = 0;
  for (let i = 1; i < n; i++) {
    if (m.seg[i] !== m.seg[i - 1]) continue;
    steps += m.idx[i] - m.idx[i - 1];
    spanUs += m.t_us[i] - m.t_us[i - 1];
  }
  let clipped = 0;
  if (d.device) {
    const a = d.device.accel_range_g * CLIP_FRACTION, g = d.device.gyro_range_dps * CLIP_FRACTION;
    for (let i = 0; i < n; i++)
      if (Math.abs(m.ax[i]) >= a || Math.abs(m.ay[i]) >= a || Math.abs(m.az[i]) >= a ||
          Math.abs(m.gx[i]) >= g || Math.abs(m.gy[i]) >= g || Math.abs(m.gz[i]) >= g) clipped++;
  }
  const amag = new Float64Array(n);
  for (let i = 0; i < n; i++) amag[i] = Math.hypot(m.ax[i], m.ay[i], m.az[i]);
  const rest = restMagnitude(amag);
  let coverage: number | null = null;
  if (n && dur > 0) {
    const from = Math.max(d.t_start_host_ms, m.t_host_ms[0]);
    const to = Math.min(d.t_stop_host_ms, m.t_host_ms[n - 1]);
    coverage = Math.max(0, Math.min(100, (100 * (to - from)) / (dur * 1000)));
  }

  const f = d.pose.t_host_ms.length;
  let maxGap: number | null = null, found = 0, vis = 0;
  for (let i = 0; i < f; i++) {
    if (i) maxGap = Math.max(maxGap ?? 0, d.pose.t_host_ms[i] - d.pose.t_host_ms[i - 1]);
    const lm = d.pose.lm[i];
    if (lm) {
      found++;
      let v = 0;
      for (let k = 11; k < N_LANDMARKS; k++) v += lm[k * LM_STRIDE + 3];
      vis += v / (N_LANDMARKS - 11);
    }
  }
  const fps = f > 1 ? ((f - 1) * 1000) / (d.pose.t_host_ms[f - 1] - d.pose.t_host_ms[0]) : null;

  const labeled: Record<string, number> = {};
  let labeledS = 0, falls = 0, deviceOnly = 0;
  for (const s of d.labels) {
    const sec = (s.t_end_host_ms - s.t_start_host_ms) / 1000;
    labeled[s.label] = (labeled[s.label] ?? 0) + sec;
    labeledS += sec;
    const def = labelById(s.label);
    if (def?.group === "fall") falls++;
    if (def?.group === "device_only") deviceOnly++;
  }

  return {
    duration_s: dur,
    imu_samples: n,
    imu_lost: d.lost_samples,
    imu_lost_pct: n + d.lost_samples ? (100 * d.lost_samples) / (n + d.lost_samples) : null,
    imu_rate_hz: spanUs > 0 ? (steps * 1e6) / spanUs : null,
    imu_clipped: clipped,
    imu_rest_g: rest.rest_g,
    imu_coverage_pct: coverage,
    device_restarts: d.device_restarts,
    duplicate_samples: d.duplicate_samples,
    camera_frames: f,
    camera_fps: fps,
    camera_max_gap_ms: maxGap,
    pose_found_pct: f ? (100 * found) / f : null,
    pose_mean_visibility: found ? vis / found : null,
    labeled_pct: dur > 0 ? Math.min(100, (100 * labeledS) / dur) : 0,
    labeled_s: labeled,
    fall_segments: falls,
    device_only_segments: deviceOnly,
    sync_markers: d.markers.filter((k) => k.kind === "sync").length,
  };
}

const fmt = (v: number | null, unit = "", digits = 1) => (v === null ? "–" : `${v.toFixed(digits)}${unit}`);
const hi = (v: number | null, warn: number, fail: number): Level => (v === null ? "info" : v >= fail ? "fail" : v >= warn ? "warn" : "ok");
const lo = (v: number | null, warn: number, fail: number): Level => (v === null ? "info" : v < fail ? "fail" : v < warn ? "warn" : "ok");

export function sessionChecks(d: SessionData, s: SessionStats = sessionStats(d)): Check[] {
  const checks: Check[] = [];
  const hasDevice = d.device !== null;
  const hasCamera = d.camera !== null;

  if (!hasDevice) {
    checks.push({ label: "IMU", value: "not recorded", level: "fail", why: "No device was selected, so this recording has no sensor data." });
  } else {
    checks.push({
      label: "IMU samples", value: s.imu_samples.toLocaleString(),
      level: s.imu_samples === 0 ? "fail" : "ok",
      why: s.imu_samples === 0 ? "Nothing arrived from the device during the recording." : `${d.device!.imu}, ${d.device!.timing} timing.`,
    });
    checks.push({
      label: "IMU lost samples", value: `${s.imu_lost} (${fmt(s.imu_lost_pct, " %", 2)})`,
      level: hi(s.imu_lost_pct, 0.1, 1),
      why: "Gaps in the device's sample counter. Lost samples are missing from imu.csv, not filled in.",
    });
    checks.push({
      label: "IMU sample rate", value: fmt(s.imu_rate_hz, " Hz", 2),
      level: s.imu_rate_hz === null ? "info" : Math.abs(s.imu_rate_hz - NOMINAL_HZ) <= 2 ? "ok" : Math.abs(s.imu_rate_hz - NOMINAL_HZ) <= 5 ? "warn" : "fail",
      why: "On the device clock. It is not exactly 100 Hz: resample to a uniform grid before training.",
    });
    checks.push({
      label: "IMU clipped samples", value: String(s.imu_clipped),
      level: s.imu_clipped === 0 ? "ok" : "warn",
      why: `Samples at or above ${CLIP_FRACTION * 100} % of full scale (±${d.device!.accel_range_g} g, ±${d.device!.gyro_range_dps} °/s). Clipped impacts understate the peak.`,
    });
    if (s.imu_samples > 0) {
      const level = restLevel(s.imu_rest_g);
      checks.push({
        label: "Acceleration at rest", value: s.imu_rest_g === null ? "no still second" : fmt(s.imu_rest_g, " g", 2),
        level: s.imu_rest_g === null ? "warn" : level,
        why: s.imu_rest_g === null
          ? "The recording has no still second, so the accelerometer scale could not be checked. Start each recording with two seconds of standing still."
          : level === "ok" ? "The stillest second reads about 1 g, as gravity should: the scale is plausible."
          : restExplanation(s.imu_rest_g),
      });
    }
    checks.push({
      label: "IMU coverage", value: fmt(s.imu_coverage_pct, " %", 1),
      level: lo(s.imu_coverage_pct, 95, 80),
      why: "Share of the recording's duration that has sensor data after mapping device time to the computer clock.",
    });
    if (s.device_restarts > 0)
      checks.push({ label: "Device restarts", value: String(s.device_restarts), level: "fail", why: "The device rebooted during the recording. Its clock restarted, so the parts are aligned separately and data in between is gone." });
    if (s.duplicate_samples > 0)
      checks.push({ label: "Resent samples", value: String(s.duplicate_samples), level: "info", why: "Samples that arrived twice. The copies were dropped." });

    const c = d.clocks[0];
    if (c && c.offset_ms !== null) {
      const drift = c.drift_ms;
      checks.push({
        label: "Camera / IMU alignment",
        value: `extra delay median ${fmt(c.delay_median_ms, " ms", 0)}, p90 ${fmt(c.delay_p90_ms, " ms", 0)}`,
        level: (c.delay_p90_ms ?? 0) > 300 || c.batches < 10 ? "warn" : "info",
        why: "Estimated from batch arrival times (minimum-delay filter). IMU times are late by the fastest batch's network delay, which this cannot measure (typically 0.1 to 0.3 s). Not verified by a sync event.",
      });
      if (drift !== null)
        checks.push({
          label: "Alignment change over the recording", value: fmt(drift, " ms", 0),
          level: Math.abs(drift) > 50 ? "warn" : "ok",
          why: "Fastest-batch offset in the last third minus the first third: clock drift plus changes in the network path. Not corrected.",
        });
    }
  }

  if (!hasCamera) {
    checks.push({ label: "Camera", value: "not recorded", level: "warn", why: "The camera was off, so there is no pose track to check labels against." });
  } else {
    checks.push({
      label: "Camera frame rate", value: `${fmt(s.camera_fps, " fps", 1)} (${s.camera_frames} frames)`,
      level: lo(s.camera_fps, 20, 10),
      why: "Frames that went through pose tracking. A slow computer or a hidden browser tab lowers it.",
    });
    checks.push({
      label: "Longest camera gap", value: fmt(s.camera_max_gap_ms, " ms", 0),
      level: hi(s.camera_max_gap_ms, 200, 1000),
      why: "Longest time between two frames. Anything that happened inside a gap was not seen.",
    });
    checks.push({
      label: "Pose found", value: fmt(s.pose_found_pct, " %", 1),
      level: lo(s.pose_found_pct, 90, 50),
      why: "Share of frames where the tracker found a person. Mean landmark visibility "
        + `${fmt(s.pose_mean_visibility, "", 2)} (the model's own confidence, not measured accuracy).`,
    });
    checks.push({
      label: "Frame timestamps", value: d.camera!.time_source === "capture" ? "camera capture time" : "arrival in the page",
      level: "info",
      why: d.camera!.time_source === "capture" ? "Each frame is stamped with the time the camera captured it."
        : "The browser did not report capture time, so frames are stamped when they reach the page (a few tens of ms late).",
    });
  }

  checks.push({
    label: "Labeled time", value: `${s.labeled_pct.toFixed(0)} % of ${s.duration_s.toFixed(1)} s`,
    level: s.labeled_pct === 0 ? "warn" : "info",
    why: s.labeled_pct === 0 ? "No labels were set. Unlabeled time is excluded from training."
      : `${s.fall_segments} fall and ${s.device_only_segments} device-only segment(s). Live labels carry the operator's reaction time at both edges.`,
  });
  return checks;
}

export { overall };

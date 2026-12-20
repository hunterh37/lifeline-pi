import { describe, expect, it } from "vitest";
import { unzipSync, strFromU8 } from "fflate";
import { LM_STRIDE, N_LANDMARKS } from "../camera/obfuscate";
import type { SamplesEvent } from "../relay";
import { bundleFiles, imuCsv, labelsCsv, poseCsv, sessionJson, zipBundle } from "../session/bundle";
import { LABELS, labelByKey } from "../session/labels";
import { sanitizeCode, SessionRecorder, sessionId } from "../session/recorder";
import { sessionChecks, sessionStats } from "../session/sessionQc";
import { overall } from "../qc";

const T0 = 1_800_000_000_000;       // host epoch ms at start
const DEV0 = 50_000_000;            // device clock (us) at start
const DELAY = 120;                  // fastest network delay, ms

function batch(first: number, n: number, opts: { skip?: number[]; device?: string; spike?: number } = {}): SamplesEvent {
  const e: SamplesEvent = { event: "samples", device_id: opts.device ?? "dev-1", recv: 0, idx: [], t_us: [], ax: [], ay: [], az: [], gx: [], gy: [], gz: [] };
  for (let k = 0; k < n; k++) {
    const idx = first + k;
    if (opts.skip?.includes(idx)) continue;
    e.idx.push(idx); e.t_us.push(DEV0 + idx * 10_000);
    e.ax.push(idx === opts.spike ? 16 : 0.01); e.ay.push(0.02); e.az.push(1.0);
    e.gx.push(1); e.gy.push(2); e.gz.push(3);
  }
  return e;
}
const arrival = (e: SamplesEvent, extra = 0) => T0 + (e.t_us[e.t_us.length - 1] - DEV0) / 1000 + DELAY + extra;
const meta = { participant: " P 01! ", form_factor: "pendant" as const, placement: "lanyard", notes: "" };
const device = { device_id: "dev-1", imu: "BMI160", timing: "fifo", accel_range_g: 16, gyro_range_dps: 2000 };
const camera = { width: 640, height: 480, mode: "pixelated" as const, grid_cols: 40, pose_model: "pose_landmarker_full", pose_delegate: "CPU", time_source: "capture" as const };
const lm = (v: number) => new Float32Array(N_LANDMARKS * LM_STRIDE).fill(v);

function record() {
  const r = new SessionRecorder();
  r.start(meta, device, camera, T0);
  for (let b = 0; b < 50; b++) {                         // 10 s of data in 200 ms batches
    const e = batch(b * 20, 20, { skip: [205, 206], spike: 400 });
    r.addSamples(e, arrival(e, b % 4 === 0 ? 0 : 35));
    if (b === 10) r.addSamples(e, arrival(e, 60));        // resent batch: duplicates
    if (b === 3) r.addSamples(batch(0, 5, { device: "other" }), T0);   // another device: ignored
  }
  for (let f = 0; f < 300; f++) r.addPose(T0 + f * 33.3, f % 10 === 0 ? null : lm(0.5));
  r.setLabel("walk", T0 + 1000);
  r.setLabel("fall_forward", T0 + 4000);
  r.addMarker("sync", T0 + 500, 'three "taps"');
  r.setLabel(null, T0 + 6000);
  r.setLabel("device_drop", T0 + 7000);
  r.beginStop(T0 + 10_000);
  const tail = batch(1000, 20);                          // arrives while draining
  r.addSamples(tail, arrival(tail));
  r.addPose(T0 + 10_100, lm(0.5));                       // camera frames after Stop are not kept
  return r.finish({ file: "video.webm", mime: "video/webm", start_host_ms: T0 + 5, bytes: 3 });
}

describe("SessionRecorder", () => {
  it("cleans the participant code and builds the session id", () => {
    expect(sanitizeCode(" Jane Doe / P-01 ")).toBe("JaneDoeP-01");
    expect(sessionId({ ...meta, participant: "P01" }, Date.UTC(2026, 11, 20, 21, 45, 3))).toBe("P01_pendant_20261220T214503Z");
  });

  it("collects IMU samples, counts lost and resent ones, keeps batches that arrive after Stop", () => {
    const d = record();
    expect(d.meta.participant).toBe("P01");
    expect(d.imu.idx.length).toBe(1018);                 // 1020 minus the 2 skipped
    expect(d.lost_samples).toBe(2);
    expect(d.duplicate_samples).toBe(18);                // the resent batch (200-219 minus the 2 skipped)
    expect(d.device_restarts).toBe(0);
    expect(d.batches.length).toBe(51);
    expect(new Set(d.imu.idx).size).toBe(d.imu.idx.length);
    // device time maps onto the host clock, late by exactly the fastest delay
    expect(d.imu.t_host_ms[0]).toBeCloseTo(T0 + DELAY, 6);
    expect(d.clocks[0].offset_ms).toBeCloseTo(T0 - DEV0 / 1000 + DELAY, 6);
  });

  it("turns label clicks into segments and closes the open one at Stop", () => {
    const d = record();
    expect(d.labels.map((s) => [s.label, s.t_start_host_ms - T0, s.t_end_host_ms - T0])).toEqual([
      ["walk", 1000, 4000], ["fall_forward", 4000, 6000], ["device_drop", 7000, 10_000],
    ]);
    expect(d.markers).toHaveLength(1);
    expect(d.pose.t_host_ms).toHaveLength(300);
  });

  it("starts a new clock segment when the device restarts", () => {
    const r = new SessionRecorder();
    r.start(meta, device, null, T0);
    const a = batch(5000, 20);
    r.addSamples(a, arrival(a));
    const b = batch(0, 20);                              // idx and device clock both restart
    r.addSamples(b, T0 + 2000);
    r.beginStop(T0 + 3000);
    const d = r.finish();
    expect(d.device_restarts).toBe(1);
    expect(d.duplicate_samples).toBe(0);
    expect(d.clocks).toHaveLength(2);
    expect(d.imu.seg[0]).toBe(0);
    expect(d.imu.seg[39]).toBe(1);
    expect(overall(sessionChecks(d))).toBe("fail");
  });

  it("ignores input while idle and refuses a second start", () => {
    const r = new SessionRecorder();
    r.addSamples(batch(0, 5), T0);
    r.addPose(T0, null);
    r.setLabel("walk", T0);
    r.start(meta, device, null, T0);
    expect(() => r.start(meta, device, null, T0)).toThrow();
    expect(r.live(T0 + 500).imu_samples).toBe(0);
    expect(r.live(T0 + 500).elapsed_s).toBeCloseTo(0.5);
  });
});

describe("session QC", () => {
  it("computes the figures from the recorded data", () => {
    const d = record();
    const s = sessionStats(d);
    expect(s.duration_s).toBe(10);
    expect(s.imu_lost_pct).toBeCloseTo((100 * 2) / 1020, 6);
    expect(s.imu_rate_hz).toBeCloseTo(100, 6);            // lost samples count as steps, so the rate is not biased
    expect(s.imu_clipped).toBe(1);
    expect(s.camera_fps).toBeCloseTo(1000 / 33.3, 3);
    expect(s.pose_found_pct).toBeCloseTo(90, 6);
    expect(s.labeled_pct).toBeCloseTo(80, 6);
    expect(s.fall_segments).toBe(1);
    expect(s.device_only_segments).toBe(1);
    expect(s.sync_markers).toBe(1);
    const checks = sessionChecks(d, s);
    const level = (label: string) => checks.find((c) => c.label === label)?.level;
    expect(level("IMU lost samples")).toBe("warn");       // 0.2 %
    expect(level("IMU clipped samples")).toBe("warn");
    expect(level("Pose found")).toBe("ok");
    expect(level("Camera / IMU alignment")).toBe("info");
    expect(overall(checks)).toBe("warn");
  });

  it("flags a recording with no device and no camera", () => {
    const r = new SessionRecorder();
    r.start(meta, null, null, T0);
    r.beginStop(T0 + 1000);
    const checks = sessionChecks(r.finish());
    expect(checks.find((c) => c.label === "IMU")?.level).toBe("fail");
    expect(checks.find((c) => c.label === "Camera")?.level).toBe("warn");
  });
});

describe("session bundle", () => {
  it("writes CSV files whose rows match the data", () => {
    const d = record();
    const imu = imuCsv(d).trim().split("\n");
    expect(imu[0]).toBe("idx,t_us,clock_segment,t_host_ms,ax_g,ay_g,az_g,gx_dps,gy_dps,gz_dps");
    expect(imu).toHaveLength(1 + 1018);
    expect(imu[1].split(",").slice(0, 3)).toEqual(["0", String(DEV0), "0"]);
    const pose = poseCsv(d).trim().split("\n");
    expect(pose[0].split(",")).toHaveLength(3 + N_LANDMARKS * LM_STRIDE);
    expect(pose[0]).toContain("left_shoulder_x");
    expect(pose[1].split(",")[2]).toBe("0");              // frame 0: no pose, cells empty
    expect(pose[1].split(",").slice(3).every((c) => c === "")).toBe(true);
    expect(pose[2].split(",")[3]).toBe("0.5");
    const labels = labelsCsv(d).trim().split("\n");
    expect(labels[2]).toBe(`fall_forward,fall,fall,1,${T0 + 4000},${T0 + 6000},2,live`);
    expect(labels[3].startsWith("device_drop,device_only,not_fall,0,")).toBe(true);
  });

  it("zips into one folder and survives a round trip", () => {
    const d = record();
    const video = new Uint8Array([1, 2, 3]);
    const zip = zipBundle(d.session_id, bundleFiles(d, "9.9.9", video));
    const files = unzipSync(zip);
    const names = Object.keys(files).sort();
    expect(names).toEqual(["README.txt", "imu.csv", "imu_batches.csv", "labels.csv", "markers.csv", "pose.csv", "session.json", "video.webm"]
      .map((n) => `${d.session_id}/${n}`).sort());
    expect(Array.from(files[`${d.session_id}/video.webm`])).toEqual([1, 2, 3]);
    const json = JSON.parse(strFromU8(files[`${d.session_id}/session.json`]));
    expect(json.schema).toBe("lifeline.session/1");
    expect(json.participant).toBe("P01");
    expect(json.camera.raw_video_saved).toBe(false);
    expect(json.qc.overall).toBe("warn");
    expect(json.studio_version).toBe("9.9.9");
    expect(strFromU8(files[`${d.session_id}/markers.csv`])).toContain('"three ""taps"""');
    expect(sessionJson(d, "x").files).toContain("video.webm");
  });
});

describe("label set", () => {
  it("has unique ids and keys, and consistent targets", () => {
    expect(new Set(LABELS.map((l) => l.id)).size).toBe(LABELS.length);
    expect(new Set(LABELS.map((l) => l.key)).size).toBe(LABELS.length);
    for (const l of LABELS) {
      expect(l.target).toBe(l.group === "fall" ? "fall" : "not_fall");
      expect(l.worn).toBe(l.group !== "device_only");
      expect(["0", "m"]).not.toContain(l.key);            // reserved: no label, sync mark
    }
    expect(labelByKey("Q")?.id).toBe("fall_forward");
  });
});

describe("session QC: accelerometer scale", () => {
  function recordScaled(scale: number, still: boolean) {
    const r = new SessionRecorder();
    r.start(meta, device, null, T0);
    for (let b = 0; b < 25; b++) {
      const e = batch(b * 20, 20);
      for (let i = 0; i < e.idx.length; i++) {
        const wobble = still ? 0 : 0.4 * Math.sin(e.idx[i] / 4);
        e.ax[i] = 0; e.ay[i] = 0; e.az[i] = scale * (1 + wobble);
      }
      r.addSamples(e, arrival(e));
    }
    r.beginStop(T0 + 5000);
    return r.finish();
  }
  const rest = (d: ReturnType<typeof recordScaled>) => sessionChecks(d).find((c) => c.label === "Acceleration at rest");

  it("passes a still second at 1 g", () => {
    const d = recordScaled(1, true);
    expect(sessionStats(d).imu_rest_g).toBeCloseTo(1, 6);
    expect(rest(d)?.level).toBe("ok");
  });

  it("fails a recording whose still second reads 8 g", () => {
    const d = recordScaled(8, true);
    expect(rest(d)?.level).toBe("fail");
    expect(rest(d)?.why).toContain("8x too large");
    expect(overall(sessionChecks(d))).toBe("fail");
  });

  it("warns when the recording has no still second to check", () => {
    const d = recordScaled(1, false);
    expect(sessionStats(d).imu_rest_g).toBeNull();
    expect(rest(d)?.level).toBe("warn");
  });
});

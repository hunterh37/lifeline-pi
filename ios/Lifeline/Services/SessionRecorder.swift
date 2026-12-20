import Foundation

/// Same label set as the Research Studio (studio/src/session/labels.ts, version 1), so recordings from the
/// Mac app and the Studio train together. Keys are the Studio's keyboard shortcuts.
struct RecLabel: Identifiable, Hashable {
    enum Group: String { case activity, fall, device_only }
    let id: String, name: String, group: Group, key: Character, isFall: Bool, worn: Bool

    static let setVersion = 1
    static let all: [RecLabel] = [
        .init(id: "stand", name: "Stand", group: .activity, key: "1", isFall: false, worn: true),
        .init(id: "walk", name: "Walk", group: .activity, key: "2", isFall: false, worn: true),
        .init(id: "stairs", name: "Stairs", group: .activity, key: "3", isFall: false, worn: true),
        .init(id: "sit_down", name: "Sit down", group: .activity, key: "4", isFall: false, worn: true),
        .init(id: "sit", name: "Sit", group: .activity, key: "5", isFall: false, worn: true),
        .init(id: "lie_down", name: "Lie down", group: .activity, key: "6", isFall: false, worn: true),
        .init(id: "lie", name: "Lie", group: .activity, key: "7", isFall: false, worn: true),
        .init(id: "bend", name: "Bend", group: .activity, key: "8", isFall: false, worn: true),
        .init(id: "jump", name: "Jump", group: .activity, key: "9", isFall: false, worn: true),
        .init(id: "fall_forward", name: "Fall forward", group: .fall, key: "q", isFall: true, worn: true),
        .init(id: "fall_backward", name: "Fall backward", group: .fall, key: "w", isFall: true, worn: true),
        .init(id: "fall_side", name: "Fall sideways", group: .fall, key: "e", isFall: true, worn: true),
        .init(id: "fall_slump", name: "Slump", group: .fall, key: "r", isFall: true, worn: true),
        .init(id: "device_drop", name: "Device dropped", group: .device_only, key: "a", isFall: false, worn: false),
        .init(id: "device_throw", name: "Device thrown", group: .device_only, key: "s", isFall: false, worn: false),
        .init(id: "device_handling", name: "Put on / take off", group: .device_only, key: "d", isFall: false, worn: false),
    ]
    static func byID(_ id: String) -> RecLabel? { all.first { $0.id == id } }
}

enum FormFactor: String, CaseIterable, Identifiable { case pendant, wrist, shoe, other; var id: String { rawValue } }

/// One-way minimum-delay clock alignment, as in studio/src/session/clock.ts:
/// host_ms ~= device_us / 1000 + min(arrival - device time of the newest sample in the batch).
struct ClockSync {
    private(set) var host: [Double] = []
    private(set) var obs: [Double] = []
    private(set) var minObs = Double.infinity

    mutating func add(hostArrivalMs: Double, deviceUs: Int64) {
        let o = hostArrivalMs - Double(deviceUs) / 1000
        host.append(hostArrivalMs); obs.append(o)
        minObs = min(minObs, o)
    }

    func toHost(_ deviceUs: Int64) -> Double? { obs.isEmpty ? nil : Double(deviceUs) / 1000 + minObs }

    func estimate() -> [String: Any] {
        let n = obs.count
        guard n > 0 else {
            return ["method": "min-delay", "offset_ms": NSNull(), "batches": 0, "delay_median_ms": NSNull(),
                    "delay_p90_ms": NSNull(), "drift_ms": NSNull(), "span_s": 0]
        }
        let d = obs.map { $0 - minObs }.sorted()
        func q(_ p: Double) -> Double {
            let i = Double(d.count - 1) * p, lo = Int(i.rounded(.down)), hi = Int(i.rounded(.up))
            return d[lo] + (d[hi] - d[lo]) * (i - Double(lo))
        }
        var drift: Any = NSNull()
        if n >= 30 {
            let third = n / 3
            drift = obs.suffix(third).min()! - obs.prefix(third).min()!
        }
        return ["method": "min-delay", "offset_ms": minObs, "batches": n, "delay_median_ms": q(0.5),
                "delay_p90_ms": q(0.9), "drift_ms": drift, "span_s": (host[n - 1] - host[0]) / 1000]
    }
}

struct SessionMeta {
    var participant = ""
    var formFactor: FormFactor = .pendant
    var placement = ""
    var notes = ""
}

/// Collects one recording (IMU, batches, labels, markers) on this computer's clock and writes a
/// `lifeline.session/1` bundle folder like the Studio's, without the camera files.
struct SessionRecorder {
    struct Segment { let label: String; let start: Double; let end: Double }
    struct Marker { let t: Double; let kind: String; let note: String }
    struct Batch { let arrival: Double; let recv: Double; let n: Int; let firstIdx: Int; let lastIdx: Int; let lastTus: Int64; let seg: Int }

    private(set) var recording = false
    /// After Stop: batches that were in flight are still accepted until endDrain().
    private(set) var draining = false
    var accepting: Bool { recording || draining }
    private(set) var meta = SessionMeta()
    private(set) var device: StreamDeviceSummary?
    private(set) var tStart: Double = 0
    private(set) var tStop: Double = 0
    private(set) var idx: [Int] = [], tUs: [Int64] = [], seg: [Int] = []
    private(set) var ax: [Double] = [], ay: [Double] = [], az: [Double] = []
    private(set) var gx: [Double] = [], gy: [Double] = [], gz: [Double] = []
    private(set) var batches: [Batch] = []
    private(set) var clocks: [ClockSync] = []
    private(set) var lost = 0, dupes = 0, restarts = 0
    private(set) var labels: [Segment] = []
    private(set) var open: (label: String, t: Double)?
    private(set) var markers: [Marker] = []
    private var lastIdx: Int?
    private var lastTus: Int64 = 0

    static func nowMs() -> Double { Date().timeIntervalSince1970 * 1000 }

    static func sanitize(_ s: String) -> String {
        String(s.trimmingCharacters(in: .whitespaces).filter { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "-" || $0 == "_") }.prefix(24))
    }

    var sessionID: String {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withYear, .withMonth, .withDay, .withTime, .withTimeZone]
        let stamp = f.string(from: Date(timeIntervalSince1970: tStart / 1000)).replacingOccurrences(of: ":", with: "")
        return "\(Self.sanitize(meta.participant).isEmpty ? "unknown" : Self.sanitize(meta.participant))_\(meta.formFactor.rawValue)_\(stamp)"
    }

    var currentLabel: String? { open?.label }
    var sampleCount: Int { idx.count }

    mutating func start(meta: SessionMeta, device: StreamDeviceSummary?, now: Double) {
        self = SessionRecorder()
        var m = meta
        m.participant = Self.sanitize(meta.participant)
        self.meta = m
        self.device = device
        tStart = now
        clocks = [ClockSync()]
        recording = true
    }

    mutating func add(_ e: StreamSamplesEvent, arrival: Double) {
        guard accepting, e.deviceId == device?.deviceId else { return }
        let n0 = idx.count
        for i in e.idx.indices {
            let id = e.idx[i], t = e.tUs[i]
            if let last = lastIdx {
                if id <= last {
                    if t < lastTus - 1_000_000 { restarts += 1; clocks.append(ClockSync()) }   // device rebooted
                    else { dupes += 1; continue }                                            // resent batch
                } else {
                    lost += id - last - 1
                }
            }
            lastIdx = id; lastTus = t
            idx.append(id); tUs.append(t); seg.append(clocks.count - 1)
            ax.append(e.ax[i]); ay.append(e.ay[i]); az.append(e.az[i])
            gx.append(e.gx[i]); gy.append(e.gy[i]); gz.append(e.gz[i])
        }
        let n = idx.count - n0
        guard n > 0 else { return }
        clocks[clocks.count - 1].add(hostArrivalMs: arrival, deviceUs: lastTus)
        batches.append(Batch(arrival: arrival, recv: e.recv, n: n, firstIdx: idx[n0], lastIdx: lastIdx!, lastTus: lastTus, seg: clocks.count - 1))
    }

    /// Starts `label` now, ending the running one; nil just ends it.
    mutating func setLabel(_ label: String?, now: Double) {
        guard recording else { return }
        if let o = open {
            if o.label == label { return }
            labels.append(Segment(label: o.label, start: o.t, end: now))
            open = nil
        }
        if let label { open = (label, now) }
    }

    mutating func addMarker(_ kind: String, note: String = "", now: Double) {
        guard recording else { return }
        markers.append(Marker(t: now, kind: kind, note: note))
    }

    mutating func stop(now: Double) {
        guard recording else { return }
        setLabel(nil, now: now)
        tStop = now
        recording = false
        draining = true
    }

    mutating func endDrain() { draining = false }

    // MARK: Bundle

    static var sessionsFolder: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appending(path: "Lifeline Sessions", directoryHint: .isDirectory)
    }

    /// Writes the bundle folder and returns its URL.
    func write(appVersion: String) throws -> URL {
        let dir = Self.sessionsFolder.appending(path: sessionID, directoryHint: .isDirectory)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        func put(_ name: String, _ text: String) throws { try text.write(to: dir.appending(path: name), atomically: true, encoding: .utf8) }
        try put("imu.csv", imuCSV())
        try put("imu_batches.csv", batchesCSV())
        try put("labels.csv", labelsCSV())
        try put("markers.csv", markersCSV())
        try put("README.txt", Self.readme)
        let json = try JSONSerialization.data(withJSONObject: sessionJSON(appVersion: appVersion), options: [.prettyPrinted, .sortedKeys])
        try json.write(to: dir.appending(path: "session.json"))
        return dir
    }

    private func r(_ v: Double?, _ digits: Int) -> String {
        guard let v, v.isFinite else { return "" }
        var s = String(format: "%.\(digits)f", v)
        if s.contains(".") { while s.hasSuffix("0") { s.removeLast() }; if s.hasSuffix(".") { s.removeLast() } }
        return s == "-0" ? "0" : s
    }

    func imuCSV() -> String {
        var rows = ["idx,t_us,clock_segment,t_host_ms,ax_g,ay_g,az_g,gx_dps,gy_dps,gz_dps"]
        rows.reserveCapacity(idx.count + 1)
        for i in idx.indices {
            rows.append("\(idx[i]),\(tUs[i]),\(seg[i]),\(r(clocks[seg[i]].toHost(tUs[i]), 3)),\(r(ax[i], 5)),\(r(ay[i], 5)),\(r(az[i], 5)),\(r(gx[i], 3)),\(r(gy[i], 3)),\(r(gz[i], 3))")
        }
        return rows.joined(separator: "\n") + "\n"
    }

    func batchesCSV() -> String {
        (["arrival_host_ms,relay_recv_s,n,first_idx,last_idx,last_t_us,clock_segment"]
         + batches.map { "\(r($0.arrival, 3)),\(r($0.recv, 6)),\($0.n),\($0.firstIdx),\($0.lastIdx),\($0.lastTus),\($0.seg)" })
            .joined(separator: "\n") + "\n"
    }

    func labelsCSV() -> String {
        (["label,group,target,device_worn,t_start_host_ms,t_end_host_ms,duration_s,source"] + labels.map { s in
            let d = RecLabel.byID(s.label)
            return [s.label, d?.group.rawValue ?? "", d.map { $0.isFall ? "fall" : "not_fall" } ?? "", d.map { $0.worn ? "1" : "0" } ?? "",
                    r(s.start, 3), r(s.end, 3), r((s.end - s.start) / 1000, 3), "live"].joined(separator: ",")
        }).joined(separator: "\n") + "\n"
    }

    func markersCSV() -> String {
        (["t_host_ms,kind,note"] + markers.map { "\(r($0.t, 3)),\($0.kind),\"\($0.note.replacingOccurrences(of: "\"", with: "\"\""))\"" })
            .joined(separator: "\n") + "\n"
    }

    // MARK: Stats and QC (same check vocabulary as the Studio: ok / warn / fail / info)

    func stats() -> [String: Any] {
        let dur = max(0, (tStop - tStart) / 1000)
        var steps = 0, spanUs: Int64 = 0
        for i in idx.indices.dropFirst() where seg[i] == seg[i - 1] {
            steps += idx[i] - idx[i - 1]; spanUs += tUs[i] - tUs[i - 1]
        }
        var clipped = 0
        if let d = device {
            let a = (d.accelRangeG ?? 16) * 0.995, g = (d.gyroRangeDps ?? 2000) * 0.995
            for i in idx.indices where max(abs(ax[i]), abs(ay[i]), abs(az[i])) >= a || max(abs(gx[i]), abs(gy[i]), abs(gz[i])) >= g { clipped += 1 }
        }
        var labeled: [String: Double] = [:]
        var labeledS = 0.0, falls = 0, deviceOnly = 0
        for s in labels {
            let sec = (s.end - s.start) / 1000
            labeled[s.label, default: 0] += sec; labeledS += sec
            if RecLabel.byID(s.label)?.group == .fall { falls += 1 }
            if RecLabel.byID(s.label)?.group == .device_only { deviceOnly += 1 }
        }
        let n = idx.count
        return [
            "duration_s": dur, "imu_samples": n, "imu_lost": lost,
            "imu_lost_pct": n + lost > 0 ? 100 * Double(lost) / Double(n + lost) : NSNull(),
            "imu_rate_hz": spanUs > 0 ? 1e6 * Double(steps) / Double(spanUs) : NSNull(),
            "imu_clipped": clipped, "device_restarts": restarts, "duplicate_samples": dupes,
            "camera_frames": 0, "labeled_pct": dur > 0 ? min(100, 100 * labeledS / dur) : 0, "labeled_s": labeled,
            "fall_segments": falls, "device_only_segments": deviceOnly,
            "sync_markers": markers.filter { $0.kind == "sync" }.count,
            "alert_markers": markers.filter { $0.kind == "alert" }.count,
        ]
    }

    func checks(_ s: [String: Any]) -> [[String: String]] {
        var c: [[String: String]] = []
        func add(_ label: String, _ value: String, _ level: String, _ why: String) { c.append(["label": label, "value": value, "level": level, "why": why]) }
        let n = s["imu_samples"] as? Int ?? 0
        if device == nil || n == 0 {
            add("IMU", "not recorded", "fail", "No samples arrived from the device during the recording.")
        } else {
            if let lp = s["imu_lost_pct"] as? Double {
                add("Lost samples", String(format: "%.2f %%", lp), lp >= 1 ? "fail" : lp >= 0.1 ? "warn" : "ok", "Gaps in the device's sample counter.")
            }
            if let hz = s["imu_rate_hz"] as? Double {
                let off = abs(hz - 100)
                add("Sample rate", String(format: "%.1f Hz", hz), off <= 2 ? "ok" : off <= 5 ? "warn" : "fail", "Device-clock rate; nominal 100 Hz.")
            }
            let cl = s["imu_clipped"] as? Int ?? 0
            add("Clipped", "\(cl)", cl > 0 ? "warn" : "ok", "Samples at the sensor's full-scale limit.")
            if restarts > 0 { add("Device restarts", "\(restarts)", "fail", "The device rebooted during the recording.") }
            if dupes > 0 { add("Resent samples", "\(dupes)", "info", "Samples that arrived twice. The copies were dropped.") }
        }
        add("Camera", "not recorded", "warn", "Recorded in the Lifeline app, which has no camera track to check labels against.")
        if labels.isEmpty { add("Labels", "none", "warn", "Nothing was labeled.") }
        return c
    }

    func sessionJSON(appVersion: String) -> [String: Any] {
        let s = stats()
        let c = checks(s)
        let overall = c.contains { $0["level"] == "fail" } ? "fail" : c.contains { $0["level"] == "warn" } ? "warn" : "ok"
        let device: Any = self.device.map { d -> [String: Any] in
            ["device_id": d.deviceId, "imu": d.imu ?? "unknown", "timing": d.timing ?? "polled",
             "accel_range_g": d.accelRangeG ?? 16, "gyro_range_dps": d.gyroRangeDps ?? 2000]
        } ?? NSNull()
        return [
            "schema": "lifeline.session/1",
            "session_id": sessionID,
            "recorder": "Lifeline app \(appVersion) (\(Self.platform))",
            "participant": meta.participant, "form_factor": meta.formFactor.rawValue,
            "placement": meta.placement, "notes": meta.notes,
            "started_utc": ISO8601DateFormatter().string(from: Date(timeIntervalSince1970: tStart / 1000)),
            "t_start_host_ms": tStart, "t_stop_host_ms": tStop, "duration_s": s["duration_s"] ?? 0,
            "time_base": "t_host_ms columns are epoch milliseconds on the recording computer's clock",
            "device": device,
            "clock_alignment": [
                "method": "min-delay",
                "note": "host_ms = t_us / 1000 + offset_ms, per clock_segment. IMU times are late by the fastest batch's network delay (not measurable here). No drift correction. Not verified by a sync event.",
                "segments": clocks.map { $0.estimate() },
            ],
            "camera": NSNull(), "video": NSNull(),
            "label_set": ["version": RecLabel.setVersion, "labels": RecLabel.all.map {
                ["id": $0.id, "group": $0.group.rawValue, "target": $0.isFall ? "fall" : "not_fall", "worn": $0.worn] as [String: Any]
            }],
            "counts": ["labels": labels.count, "markers": markers.count],
            "stats": s,
            "qc": ["overall": overall, "checks": c],
            "files": ["session.json", "imu.csv", "imu_batches.csv", "labels.csv", "markers.csv", "README.txt"],
        ]
    }

    static var platform: String {
        #if targetEnvironment(macCatalyst)
        "Mac"
        #else
        "iPhone/iPad"
        #endif
    }

    static let readme = """
    Lifeline session bundle (lifeline.session/1), recorded in the Lifeline app (no camera).

    All t_host_ms columns are epoch milliseconds on the recording computer's clock.

    imu.csv          idx: device sample counter (a gap = lost samples, they are NOT filled in)
                     t_us: device clock, microseconds since boot
                     clock_segment: increases if the device restarted during the recording
                     t_host_ms: t_us mapped to the computer clock (see session.json clock_alignment)
                     ax_g ay_g az_g: acceleration in g;  gx_dps gy_dps gz_dps: angular rate in deg/s
                     The sample rate is close to but not exactly 100 Hz. Resample before training.
    imu_batches.csv  one row per network batch: when it arrived, which samples it carried
    labels.csv       label segments. source "live" = clicked during the recording, so both edges
                     carry the operator's reaction time. Time outside segments is unlabeled.
    markers.csv      kind "sync": sync gesture; "note": operator note; "alert": the relay raised an
                     alert for this device (the note says which); a SIMULATED demo fall says so.
    session.json     metadata, clock alignment estimate and the quality report. Read qc first.

    """
}

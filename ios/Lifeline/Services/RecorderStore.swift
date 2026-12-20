import Foundation
import SwiftUI
import simd

/// Mahony complementary filter, the same as server/app/motion.py `orientations`: integrates the gyro and
/// pulls toward the measured gravity direction when |a| is close to 1 g. World z is up.
struct OrientationFilter {
    private(set) var q = simd_quatd(ix: 0, iy: 0, iz: 0, r: 1)
    private var lastT: Double?
    private var started = false
    var kp = 2.0

    mutating func reset() { self = OrientationFilter() }

    mutating func update(t: Double, a: SIMD3<Double>, gDps: SIMD3<Double>) {
        let mag = simd_length(a)
        if !started {
            guard mag > 0.5 else { return }
            q = simd_quatd(from: simd_normalize(a), to: SIMD3(0, 0, 1))
            started = true
            lastT = t
            return
        }
        let dt = min(max(t - (lastT ?? t), 0), 0.05)
        lastT = t
        var w = gDps * (.pi / 180)
        if mag > 0.85 && mag < 1.15 {
            let up = q.inverse.act(SIMD3(0, 0, 1))
            w += kp * simd_cross(a / mag, up)
        }
        q = simd_normalize(q * simd_quatd(ix: w.x * dt / 2, iy: w.y * dt / 2, iz: w.z * dt / 2, r: 1))
    }
}

@MainActor
final class RecorderStore: ObservableObject {
    @Published var devices: [StreamDeviceSummary] = []
    @Published var deviceID: String?
    @Published var connected = false
    @Published var lastError: String?
    /// Device rotation since "Zero" (or since connecting), SceneKit frame.
    @Published var rotation = simd_quatf(ix: 0, iy: 0, iz: 0, r: 1)
    @Published var tilt: Double = 0
    @Published var accel: [(t: Double, a: Double)] = []        // last 10 s of |a| at ~50 Hz
    @Published var peakRecent: Double = 0
    @Published var rec = SessionRecorder()
    @Published var elapsed: Double = 0
    @Published var saved: [URL] = []
    @Published var lastSaved: URL?
    @Published var demoRunning = false

    private var socket: URLSessionWebSocketTask?
    private var filter = OrientationFilter()
    private var reference: simd_quatd?
    private var lastPlot: Double = -1
    private var clock: Task<Void, Never>?
    private let api = APIClient.shared

    var selected: StreamDeviceSummary? { devices.first { $0.deviceId == deviceID } }

    // MARK: Devices + live socket

    func refreshDevices() async {
        do {
            devices = try await api.streamDevices()
            if deviceID == nil || !devices.contains(where: { $0.deviceId == deviceID }) {
                if let pick = devices.first(where: { $0.live == true }) ?? devices.first { select(pick.deviceId) }
            }
            lastError = nil
        } catch {
            lastError = "Can't reach the relay's stream at \(api.baseURL.absoluteString)"
        }
        loadSaved()
    }

    func select(_ id: String) {
        guard id != deviceID || socket == nil else { return }
        if rec.accepting { return }          // never switch devices in the middle of a recording
        deviceID = id
        filter.reset(); reference = nil; accel = []; peakRecent = 0
        connect()
    }

    func connect() {
        socket?.cancel()
        guard let id = deviceID else { return }
        let task = URLSession.shared.webSocketTask(with: api.streamSocketURL(id))
        socket = task
        task.resume()
        connected = true
        receive(task)
    }

    func disconnect() {
        socket?.cancel(); socket = nil; connected = false
    }

    private func receive(_ task: URLSessionWebSocketTask) {
        task.receive { [weak self] result in
            let arrival = SessionRecorder.nowMs()      // as early as possible, for clock alignment
            Task { @MainActor in
                guard let self, self.socket === task else { return }
                switch result {
                case .success(.string(let text)):
                    self.handle(text, arrival: arrival)
                    self.receive(task)
                case .success:
                    self.receive(task)
                case .failure:
                    self.connected = false
                    try? await Task.sleep(for: .seconds(2))
                    if self.socket === task { self.connect() }
                }
            }
        }
    }

    private func handle(_ text: String, arrival: Double) {
        let data = Data(text.utf8)
        guard let head = try? APIClient.decoder.decode(SocketEvent.self, from: data) else { return }
        switch head.event {
        case "samples":
            guard let e = try? APIClient.decoder.decode(StreamSamplesEvent.self, from: data) else { return }
            connected = true
            if rec.accepting { rec.add(e, arrival: arrival) }
            live(e)
        case "stats":
            struct Env: Decodable { let data: StreamDeviceSummary }
            if let s = try? APIClient.decoder.decode(Env.self, from: data).data,
               let i = devices.firstIndex(where: { $0.deviceId == s.deviceId }) { devices[i] = s }
        default: break
        }
    }

    private func live(_ e: StreamSamplesEvent) {
        for i in e.idx.indices {
            let t = Double(e.tUs[i]) / 1e6
            let a = SIMD3(e.ax[i], e.ay[i], e.az[i])
            filter.update(t: t, a: a, gDps: SIMD3(e.gx[i], e.gy[i], e.gz[i]))
            if t < lastPlot - 1 { accel = []; lastPlot = -1 }       // device rebooted
            if t - lastPlot >= 0.02 {
                lastPlot = t
                accel.append((t, simd_length(a)))
            }
        }
        if let last = accel.last?.t, let k = accel.firstIndex(where: { $0.t >= last - 10 }), k > 0 { accel.removeFirst(k) }
        peakRecent = accel.map(\.a).max() ?? 0
        if reference == nil { reference = filter.q }
        let rel = simd_normalize(filter.q * reference!.inverse)
        rotation = rel.sceneKit
        let up = rel.act(SIMD3(0, 0, 1))
        tilt = acos(max(-1, min(1, up.z))) * 180 / .pi
    }

    /// The device's current pose becomes "standing".
    func zero() { reference = filter.q }

    // MARK: Recording

    func start(meta: SessionMeta) {
        rec.start(meta: meta, device: selected, now: SessionRecorder.nowMs())
        clock?.cancel()
        clock = Task { [weak self] in
            while !Task.isCancelled {
                guard let self else { return }
                self.elapsed = (SessionRecorder.nowMs() - self.rec.tStart) / 1000
                try? await Task.sleep(for: .milliseconds(250))
            }
        }
    }

    func setLabel(_ id: String?) { rec.setLabel(id, now: SessionRecorder.nowMs()) }
    func marker(_ kind: String, _ note: String = "") { rec.addMarker(kind, note: note, now: SessionRecorder.nowMs()) }

    /// Called for every alert the app sees arrive while recording.
    func noteAlert(_ a: LifeAlert) {
        guard rec.recording, a.deviceId == rec.device?.deviceId else { return }
        var note = "\(a.kind.rawValue) alert \(a.id)"
        if let g = a.peakG { note += String(format: ", peak %.1f g", g) }
        if a.isSimulated { note += ", SIMULATED" }
        marker("alert", note)
    }

    func stop() async {
        rec.stop(now: SessionRecorder.nowMs())
        clock?.cancel()
        // Batches still in flight when Stop was pressed belong to the recording: wait for them briefly.
        try? await Task.sleep(for: .milliseconds(600))
        rec.endDrain()
        do {
            let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "?"
            lastSaved = try rec.write(appVersion: v)
            lastError = nil
        } catch {
            lastError = "Couldn't save the session: \(error.localizedDescription)"
        }
        loadSaved()
    }

    func loadSaved() {
        let dir = SessionRecorder.sessionsFolder
        let items = (try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: [.creationDateKey])) ?? []
        saved = items.filter { $0.hasDirectoryPath }.sorted { $0.lastPathComponent > $1.lastPathComponent }
    }

    // MARK: Demo fall (simulated, no hardware)

    func demoFall(_ direction: FallDirection) async {
        demoRunning = true
        defer { demoRunning = false }
        do {
            let r = try await api.demoFall(direction)
            await refreshDevices()
            if !rec.recording { select(r.deviceId) }
            try? await Task.sleep(for: .seconds(10))
        } catch {
            lastError = "The relay refused the demo fall (is one already running?)"
        }
    }
}

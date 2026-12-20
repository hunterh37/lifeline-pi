import AVFoundation
import Foundation
import SwiftUI
import UIKit

@MainActor
final class SonarStore: ObservableObject {
    static let demoDeviceID = "echostep-demo"

    @Published var deviceID: String = SonarStore.demoDeviceID
    @Published var devices: [SonarDeviceSummary] = []
    @Published var map: SonarMap?
    @Published var livePose: SonarPose?
    @Published var liveStats: SonarStats?
    @Published var liveGait: SonarGait?
    @Published var warning: SonarWarning?
    @Published var warningShownAt: Date?
    @Published var lastEventAt: Date?
    @Published var lastError: String?
    @Published var busy = false

    private let api = APIClient.shared
    private var observer: NSObjectProtocol?
    private var pollTask: Task<Void, Never>?
    private var lastFetch = Date.distantPast
    private var pendingFetch: Task<Void, Never>?
    private var lastWarningKey: String?
    private var userPickedDevice = false
    private let voice = AVSpeechSynthesizer()

    var isLive: Bool {
        guard let lastEventAt else { return false }
        return Date().timeIntervalSince(lastEventAt) < 5
    }

    var stats: SonarStats? { liveStats ?? map?.stats }
    var pose: SonarPose? { livePose ?? map?.pose }
    var gait: SonarGait? { liveGait ?? map?.gait }

    init() {
        observer = NotificationCenter.default.addObserver(forName: .lifelineSocketEvent, object: nil, queue: .main) { [weak self] note in
            guard let event = note.userInfo?["event"] as? String, event == "sonar",
                  let data = note.userInfo?["data"] as? Data else { return }
            MainActor.assumeIsolated { self?.handleSocket(data) }
        }
    }

    deinit {
        if let observer { NotificationCenter.default.removeObserver(observer) }
    }

    // MARK: Lifecycle (tab visible)

    func startPolling() {
        pollTask?.cancel()
        pollTask = Task { [weak self] in
            await self?.refreshDevices()
            while !Task.isCancelled {
                await self?.fetchMap()
                try? await Task.sleep(for: .seconds(2))
            }
        }
    }

    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
    }

    func select(_ id: String) {
        userPickedDevice = true
        deviceID = id
        map = nil; livePose = nil; liveStats = nil; liveGait = nil
        Task { await fetchMap() }
    }

    // MARK: Networking

    func refreshDevices() async {
        do {
            devices = try await api.sonarDevices()
            if !userPickedDevice {
                // Prefer a real device that has data; fall back to the demo walker.
                let real = devices.filter { $0.deviceId != Self.demoDeviceID }
                    .sorted { ($0.points ?? 0) > ($1.points ?? 0) }
                deviceID = real.first?.deviceId ?? devices.first?.deviceId ?? Self.demoDeviceID
            }
            lastError = nil
        } catch {
            lastError = "Can't reach relay at \(api.baseURL.absoluteString)"
        }
    }

    func fetchMap() async {
        lastFetch = Date()
        do {
            let m = try await api.sonarMap(deviceID)
            if m != map { map = m }
            livePose = nil
            liveStats = nil
            liveGait = nil
            if let w = m.warning { present(w) }
            lastError = nil
        } catch let e as URLError where e.code == .badServerResponse {
            // No map yet for this device (404) – not a connectivity problem.
            map = nil
            lastError = nil
        } catch {
            lastError = "Can't reach relay at \(api.baseURL.absoluteString)"
        }
    }

    private func scheduleFetch() {
        guard pendingFetch == nil else { return }
        let wait = max(0, 1.0 - Date().timeIntervalSince(lastFetch))
        pendingFetch = Task { [weak self] in
            if wait > 0 { try? await Task.sleep(for: .seconds(wait)) }
            await self?.fetchMap()
            self?.pendingFetch = nil
        }
    }

    private func handleSocket(_ data: Data) {
        struct Envelope: Decodable { let data: SonarLiveEvent }
        guard let e = try? APIClient.decoder.decode(Envelope.self, from: data) else { return }
        if e.data.deviceId != deviceID {
            if !userPickedDevice && deviceID == Self.demoDeviceID && map == nil {
                deviceID = e.data.deviceId
            } else {
                return
            }
        }
        lastEventAt = Date()
        if let p = e.data.pose { livePose = p }
        if let s = e.data.stats { liveStats = s }
        if let g = e.data.gait { liveGait = g }
        if let w = e.data.warning { present(w) }
        scheduleFetch()
    }

    private func present(_ w: SonarWarning) {
        let key = "\(w.kind ?? "")|\(w.label ?? "")|\(w.at?.value ?? "")"
        guard key != lastWarningKey else { return }
        lastWarningKey = key
        warning = w
        warningShownAt = Date()
        UINotificationFeedbackGenerator().notificationOccurred(.warning)
        speak(w)
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(5))
            guard let self, self.lastWarningKey == key else { return }
            withAnimation { self.warning = nil }
        }
    }

    /// Says the warning out loud, calmly ("Careful: new object ahead"), so the wearer hears it without looking.
    private func speak(_ w: SonarWarning) {
        guard UserDefaults.standard.object(forKey: "speakWarnings") as? Bool ?? true else { return }
        let text = w.label?.isEmpty == false ? w.label! : "Careful, something ahead"
        let u = AVSpeechUtterance(string: text)
        u.rate = AVSpeechUtteranceDefaultSpeechRate * 0.9
        u.pitchMultiplier = 0.95
        voice.stopSpeaking(at: .immediate)
        try? AVAudioSession.sharedInstance().setCategory(.playback, options: [.duckOthers])
        voice.speak(u)
    }

    // MARK: Actions

    func reset() async { await run { try await self.api.sonarReset(self.deviceID) } }
    func baseline() async { await run { try await self.api.sonarBaseline(self.deviceID) } }

    func demo() async {
        // The demo walk always feeds its own simulated device so it never pollutes a real map.
        if deviceID != Self.demoDeviceID {
            deviceID = Self.demoDeviceID
            map = nil; livePose = nil; liveStats = nil; liveGait = nil
        }
        userPickedDevice = true
        await run { try await self.api.sonarDemo(self.deviceID) }
    }

    private func run(_ op: @escaping () async throws -> Void) async {
        busy = true
        defer { busy = false }
        do {
            try await op()
            UIImpactFeedbackGenerator(style: .medium).impactOccurred()
            await fetchMap()
            await refreshDevices()
        } catch {
            lastError = "Request failed: \(error.localizedDescription)"
        }
    }
}

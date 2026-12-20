import Foundation
import SwiftUI

@MainActor
final class AlertStore: ObservableObject {
    @Published var alerts: [LifeAlert] = []
    @Published var devices: [LifelineDevice] = []
    @Published var connected = false
    @Published var lastError: String?
    /// A fall alert that just arrived live: RootView shows its 3D replay on top of whatever tab is open.
    @Published var fallToShow: String?

    private var socket: URLSessionWebSocketTask?
    private let api = APIClient.shared

    var openAlerts: [LifeAlert] { alerts.filter { $0.status != .resolved } }
    var history: [LifeAlert] { alerts.filter { $0.status == .resolved } }

    func start() async {
        await refresh()
        connectSocket()
    }

    func refresh() async {
        do {
            async let a = api.alerts()
            async let d = api.devices()
            (alerts, devices) = try await (a, d)
            lastError = nil
        } catch {
            lastError = "Can't reach relay at \(api.baseURL.absoluteString)"
        }
    }

    func acknowledge(_ alert: LifeAlert) async {
        if let updated = try? await api.acknowledge(alert.id) { upsert(updated) }
    }

    func resolve(_ alert: LifeAlert, note: String) async {
        if let updated = try? await api.resolve(alert.id, note: note) { upsert(updated) }
    }

    private func upsert(_ alert: LifeAlert) {
        if let i = alerts.firstIndex(where: { $0.id == alert.id }) {
            alerts[i] = alert
        } else {
            alerts.insert(alert, at: 0)
            Haptics.alarm()
            if alert.kind == .fall && alert.status == .open { fallToShow = alert.id }
        }
    }

    private func upsert(_ device: LifelineDevice) {
        if let i = devices.firstIndex(where: { $0.id == device.id }) { devices[i] = device } else { devices.append(device) }
    }

    // MARK: WebSocket live feed

    func connectSocket() {
        socket?.cancel()
        let task = URLSession.shared.webSocketTask(with: api.socketURL())
        socket = task
        task.resume()
        connected = true
        receive(on: task)
    }

    private func receive(on task: URLSessionWebSocketTask) {
        task.receive { [weak self] result in
            Task { @MainActor in
                guard let self else { return }
                switch result {
                case .success(.string(let text)):
                    self.handle(text)
                    self.receive(on: task)
                case .success:
                    self.receive(on: task)
                case .failure:
                    self.connected = false
                    try? await Task.sleep(for: .seconds(3))
                    self.connectSocket()
                }
            }
        }
    }

    private func handle(_ text: String) {
        struct Envelope<T: Decodable>: Decodable { let event: String; let data: T }
        let data = Data(text.utf8)
        let dec = APIClient.decoder
        guard let head = try? dec.decode(SocketEvent.self, from: data) else { return }
        switch head.event {
        case "alert": if let e = try? dec.decode(Envelope<LifeAlert>.self, from: data) { upsert(e.data) }
        case "device": if let e = try? dec.decode(Envelope<LifelineDevice>.self, from: data) { upsert(e.data) }
        default:
            // Forward everything else (e.g. "sonar") to other stores.
            NotificationCenter.default.post(name: .lifelineSocketEvent, object: nil,
                                            userInfo: ["event": head.event, "data": data])
        }
    }
}

extension Notification.Name {
    static let lifelineSocketEvent = Notification.Name("lifelineSocketEvent")
}

enum Haptics {
    static func alarm() {
        UINotificationFeedbackGenerator().notificationOccurred(.error)
    }
}

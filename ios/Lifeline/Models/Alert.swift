import Foundation

enum AlertKind: String, Codable, CaseIterable {
    case sos, fall, inactivity, low_battery

    var title: String {
        switch self {
        case .sos: "SOS pressed"
        case .fall: "Fall detected"
        case .inactivity: "No movement"
        case .low_battery: "Battery low"
        }
    }

    var symbol: String {
        switch self {
        case .sos: "sos.circle.fill"
        case .fall: "figure.fall"
        case .inactivity: "zzz"
        case .low_battery: "battery.25"
        }
    }
}

enum AlertStatus: String, Codable { case open, acknowledged, resolved }

struct LifeAlert: Codable, Identifiable, Equatable {
    let id: String
    let deviceId: String
    let kind: AlertKind
    var status: AlertStatus
    let createdAt: Date
    var batteryPct: Int?
    var peakG: Double?
    var lat: Double?
    var lon: Double?
    var acknowledgedBy: String?
    var resolvedNote: String?
    /// "imu", "button", "room_sensor" or "simulated".
    var source: String?
    /// Fall replay summary; the frames come from APIClient.alertMotion.
    var motion: AlertMotionSummary?

    var isSimulated: Bool { source == "simulated" }
}

struct LifelineDevice: Codable, Identifiable, Equatable {
    var id: String { deviceId }
    let deviceId: String
    let lastSeen: Date
    var batteryPct: Int?
    var online: Bool?
    var volume: Int?
}

struct SocketEvent: Decodable {
    let event: String
}

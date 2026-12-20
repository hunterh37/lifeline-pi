import Foundation

/// Decodes a JSON string, number or bool into a String, so ids and timestamps survive either encoding.
struct FlexString: Codable, Equatable, Hashable {
    let value: String
    init(_ value: String) { self.value = value }
    init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if let s = try? c.decode(String.self) { value = s }
        else if let i = try? c.decode(Int.self) { value = String(i) }
        else if let d = try? c.decode(Double.self) { value = String(d) }
        else if let b = try? c.decode(Bool.self) { value = String(b) }
        else { value = "" }
    }
    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        try c.encode(value)
    }
}

struct SonarDeviceSummary: Codable, Identifiable, Equatable {
    var id: String { deviceId }
    let deviceId: String
    var steps: Int?
    var points: Int?
    var updatedAt: FlexString?
}

struct SonarPose: Codable, Equatable {
    var x: Double
    var y: Double
    var z: Double
    var yawDeg: Double?
    var pitchDeg: Double?
}

enum HazardKind: String, Codable {
    case edge, drop, clutter, new, unknown

    init(from decoder: Decoder) throws {
        let raw = (try? decoder.singleValueContainer().decode(String.self)) ?? ""
        self = HazardKind(rawValue: raw) ?? .unknown
    }

    var title: String {
        switch self {
        case .edge: "Edge"
        case .drop: "Drop"
        case .clutter: "Clutter"
        case .new: "New object"
        case .unknown: "Hazard"
        }
    }

    var symbol: String {
        switch self {
        case .edge: "square.split.diagonal"
        case .drop: "arrow.down.to.line"
        case .clutter: "shippingbox.fill"
        case .new: "sparkles"
        case .unknown: "exclamationmark.triangle.fill"
        }
    }
}

struct SonarHazard: Codable, Identifiable, Equatable {
    let id: FlexString
    let kind: HazardKind
    let x: Double
    let y: Double
    var z: Double?
    var sizeM: Double?
    var label: String?
    var isNew: Bool?

    var displayLabel: String { (label?.isEmpty == false ? label! : kind.title) }
    var flaggedNew: Bool { isNew == true || kind == .new }
}

struct SonarStats: Codable, Equatable {
    var points: Int?
    var steps: Int?
    var distanceM: Double?
    var pings: Int?
    var hazards: Int?
}

/// Walking metrics from the shoe (relay: app/sonar/gait.py). risk is a screening band, not a diagnosis.
struct SonarGait: Codable, Equatable {
    var strides: Int?
    var speedMps: Double?
    var cadenceSpm: Double?
    var strideM: Double?
    var strideCvPct: Double?
    var stumbles: Int?
    var warnings: Int?
    var risk: String?
    var reasons: [String]?
}

struct SonarWarning: Codable, Equatable {
    var kind: String?
    var label: String?
    var at: FlexString?
}

struct SonarRoom: Codable, Equatable {
    var min: [Double]
    var max: [Double]
}

struct SonarMap: Codable, Equatable {
    let deviceId: String
    var updatedAt: FlexString?
    var points: [[Double]]
    var path: [[Double]]
    var pose: SonarPose?
    var hazards: [SonarHazard]
    var stats: SonarStats?
    var warning: SonarWarning?
    var gait: SonarGait?
    var room: SonarRoom?

    enum CodingKeys: String, CodingKey {
        case deviceId, updatedAt, points, path, pose, hazards, stats, warning, gait, room
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        deviceId = try c.decode(String.self, forKey: .deviceId)
        updatedAt = try? c.decodeIfPresent(FlexString.self, forKey: .updatedAt)
        points = (try? c.decodeIfPresent([[Double]].self, forKey: .points)) ?? []
        path = (try? c.decodeIfPresent([[Double]].self, forKey: .path)) ?? []
        pose = try? c.decodeIfPresent(SonarPose.self, forKey: .pose)
        hazards = (try? c.decodeIfPresent([SonarHazard].self, forKey: .hazards)) ?? []
        stats = try? c.decodeIfPresent(SonarStats.self, forKey: .stats)
        warning = try? c.decodeIfPresent(SonarWarning.self, forKey: .warning)
        gait = try? c.decodeIfPresent(SonarGait.self, forKey: .gait)
        room = try? c.decodeIfPresent(SonarRoom.self, forKey: .room)
    }
}

/// Live update pushed over the /ws socket as {"event":"sonar","data":{...}}.
struct SonarLiveEvent: Codable, Equatable {
    let deviceId: String
    var pose: SonarPose?
    var stats: SonarStats?
    var warning: SonarWarning?
    var gait: SonarGait?
}

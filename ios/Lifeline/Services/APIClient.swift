import Foundation

final class APIClient {
    static let shared = APIClient()

    var baseURL: URL {
        URL(string: UserDefaults.standard.string(forKey: "serverURL") ?? "http://localhost:8000")!
    }
    var caregiverName: String {
        UserDefaults.standard.string(forKey: "caregiverName") ?? "Caregiver"
    }

    static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        d.dateDecodingStrategy = .custom { decoder in
            // REST sends "2026-12-20T21:32:09.67Z"; the websocket (json.dumps default=str) sends
            // "2026-12-20 21:32:09.67+00:00". Accept both so live updates aren't silently dropped.
            let s = try decoder.singleValueContainer().decode(String.self).replacingOccurrences(of: " ", with: "T")
            let f = ISO8601DateFormatter()
            f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
            if let date = f.date(from: s) { return date }
            f.formatOptions = [.withInternetDateTime]
            if let date = f.date(from: s) { return date }
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "bad date \(s)"))
        }
        return d
    }()

    private func request<T: Decodable>(_ path: String, method: String = "GET", body: [String: Any]? = nil) async throws -> T {
        // appending(path:) would percent-encode a "?", so the query is attached separately.
        let parts = path.split(separator: "?", maxSplits: 1).map(String.init)
        var comps = URLComponents(url: baseURL.appending(path: parts[0]), resolvingAgainstBaseURL: false)!
        if parts.count == 2 { comps.percentEncodedQuery = parts[1] }
        var req = URLRequest(url: comps.url!)
        req.httpMethod = method
        if let body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
        return try Self.decoder.decode(T.self, from: data)
    }

    func alerts() async throws -> [LifeAlert] { try await request("alerts") }
    func devices() async throws -> [LifelineDevice] { try await request("devices") }

    func acknowledge(_ id: String) async throws -> LifeAlert {
        try await request("alerts/\(id)/ack", method: "POST", body: ["caregiver": caregiverName])
    }

    func resolve(_ id: String, note: String?) async throws -> LifeAlert {
        try await request("alerts/\(id)/resolve", method: "POST", body: ["note": note ?? ""])
    }

    func registerPush(token: String) async throws {
        struct R: Decodable { let registered: Bool }
        let _: R = try await request("push/register", method: "POST", body: ["token": token, "caregiver": caregiverName])
    }

    // MARK: EchoStep sonar map

    struct OK: Decodable { let ok: Bool? }

    func sonarDevices() async throws -> [SonarDeviceSummary] { try await request("sonar") }
    func sonarMap(_ id: String) async throws -> SonarMap { try await request("sonar/\(id)/map") }
    func sonarReset(_ id: String) async throws { let _: OK = try await request("sonar/\(id)/reset", method: "POST", body: [:]) }
    func sonarBaseline(_ id: String) async throws { let _: OK = try await request("sonar/\(id)/baseline", method: "POST", body: [:]) }
    func sonarDemo(_ id: String) async throws { let _: OK = try await request("sonar/\(id)/demo", method: "POST", body: [:]) }

    // MARK: Fall replay, demo fall

    func alertMotion(_ id: String) async throws -> FallClip { try await request("alerts/\(id)/motion") }

    struct DemoFall: Decodable { let ok: Bool; let deviceId: String; let alertInS: Double? }
    /// SIMULATED fall on the relay's "demo-pendant": streams ~10 s live, then raises a fall alert.
    func demoFall(_ direction: FallDirection, deviceID: String = "demo-pendant") async throws -> DemoFall {
        try await request("alerts/demo-fall?direction=\(direction.rawValue)&device_id=\(deviceID)", method: "POST", body: [:])
    }

    // MARK: Device sound (buzzer volume, test beeps)

    func soundSettings(_ id: String) async throws -> DeviceSoundSettings { try await request("devices/\(id)/settings") }
    func setVolume(_ id: String, _ volume: Int) async throws -> DeviceSoundSettings {
        try await request("devices/\(id)/volume", method: "POST", body: ["volume": volume])
    }
    func testSound(_ id: String) async throws -> DeviceSoundSettings {
        try await request("devices/\(id)/test-sound", method: "POST", body: [:])
    }

    // MARK: Research stream (recorder)

    var streamToken: String { UserDefaults.standard.string(forKey: "streamToken") ?? "" }

    func streamDevices() async throws -> [StreamDeviceSummary] {
        try await request(streamToken.isEmpty ? "stream/devices" : "stream/devices?token=\(streamToken)")
    }

    func streamSocketURL(_ deviceID: String) -> URL {
        var c = URLComponents(url: baseURL.appending(path: "stream/live/\(deviceID)"), resolvingAgainstBaseURL: false)!
        c.scheme = (c.scheme == "https") ? "wss" : "ws"
        if !streamToken.isEmpty { c.queryItems = [URLQueryItem(name: "token", value: streamToken)] }
        return c.url!
    }

    func socketURL() -> URL {
        var c = URLComponents(url: baseURL.appending(path: "ws"), resolvingAgainstBaseURL: false)!
        c.scheme = (c.scheme == "https") ? "wss" : "ws"
        return c.url!
    }
}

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
            let s = try decoder.singleValueContainer().decode(String.self)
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
        var req = URLRequest(url: baseURL.appending(path: path))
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
    func devices() async throws -> [PiDevice] { try await request("devices") }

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

    func socketURL() -> URL {
        var c = URLComponents(url: baseURL.appending(path: "ws"), resolvingAgainstBaseURL: false)!
        c.scheme = (c.scheme == "https") ? "wss" : "ws"
        return c.url!
    }
}

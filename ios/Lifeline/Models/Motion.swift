import Foundation
import simd

/// Fall replay summary the relay attaches to a fall alert (server/app/motion.py).
struct AlertMotionSummary: Codable, Equatable {
    var peakG: Double?
    var freefallS: Double?
    var dropMRough: Double?
    var peakRotationDps: Double?
    var finalTiltDeg: Double?
    var posture: String?
    var stillAfter: Bool?
    var preS: Double?
    var postS: Double?
}

/// GET /alerts/{id}/motion. Frames at 50 Hz, columns in `columns`:
/// t (s from impact), a (|a| in g), ax ay az, gx gy gz, qw qx qy qz (rotation since the clip start,
/// world z up), tilt (deg from the starting "up").
struct FallClip: Codable, Equatable {
    let deviceId: String
    let hz: Double
    let columns: [String]
    let frames: [[Double]]
    let summary: AlertMotionSummary
    var note: String?

    struct Frame: Equatable {
        let t: Double
        let a: Double
        let rotation: simd_quatd     // world z-up
        let tilt: Double
    }

    var parsed: [Frame] {
        func col(_ name: String) -> Int? { columns.firstIndex(of: name) }
        guard let it = col("t"), let ia = col("a"), let iw = col("qw"), let ix = col("qx"),
              let iy = col("qy"), let iz = col("qz"), let itl = col("tilt") else { return [] }
        return frames.compactMap { f in
            guard f.count > max(it, ia, iw, ix, iy, iz, itl) else { return nil }
            return Frame(t: f[it], a: f[ia], rotation: simd_quatd(ix: f[ix], iy: f[iy], iz: f[iz], r: f[iw]), tilt: f[itl])
        }
    }
}

/// GET /devices/{id}/settings
struct DeviceSoundSettings: Codable, Equatable {
    let deviceId: String
    var volume: Int?
    var test: Int?
    var reportedVolume: Int?
}

/// GET /stream/devices (one row per device sending the research stream).
struct StreamDeviceSummary: Codable, Identifiable, Equatable {
    var id: String { deviceId }
    let deviceId: String
    var imu: String?
    var timing: String?
    var accelRangeG: Double?
    var gyroRangeDps: Double?
    var live: Bool?
    var samples: Int?
    var lostSamples: Int?
}

/// WS /stream/live/{id} "samples" event (columns, one entry per sample).
struct StreamSamplesEvent: Decodable {
    let deviceId: String
    let recv: Double
    let idx: [Int]
    let tUs: [Int64]
    let ax: [Double], ay: [Double], az: [Double]
    let gx: [Double], gy: [Double], gz: [Double]
}

enum FallDirection: String, CaseIterable, Identifiable {
    case forward, backward, left, right
    var id: String { rawValue }
    var title: String { rawValue.capitalized }
}

/// World z-up (relay) to SceneKit y-up: (x, y, z) -> (x, z, -y). A proper rotation, so a quaternion's
/// vector part maps the same way.
extension simd_quatd {
    var sceneKit: simd_quatf {
        simd_quatf(ix: Float(imag.x), iy: Float(imag.z), iz: Float(-imag.y), r: Float(real))
    }
}

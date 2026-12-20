import SceneKit
import SwiftUI
import UIKit

enum SonarCameraMode: String, CaseIterable, Identifiable {
    case orbit = "3D", top = "Top"
    var id: String { rawValue }
}

/// Steady brand on a dim night-indigo scene: no red, hazards are steady amber.
enum SonarPalette {
    static let background = UIColor(hex: 0x15162E)   // deeper Night Indigo, low glare
    static let floor = UIColor(hex: 0x3FB3A4)        // Settle Teal, lifted for a dark scene
    static let low = UIColor(hex: 0xA99BE6)          // soft Purple Day
    static let furniture = UIColor(hex: 0x7A66C7)    // Purple Day
    static let wall = UIColor(hex: 0xC9C7E3)         // Haze lavender
    static let hazard = UIColor(hex: 0xE8A317)       // Amber
    static let newHazard = UIColor(hex: 0xF6D47A)    // pale amber

    static func forClass(_ cls: Int) -> UIColor {
        switch cls {
        case 0: floor
        case 1: low
        case 2: furniture
        case 3: wall
        default: hazard
        }
    }
}

extension UIColor {
    convenience init(hex: UInt32, alpha: CGFloat = 1) {
        self.init(red: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
                  blue: CGFloat(hex & 0xFF) / 255, alpha: alpha)
    }
}

/// World frame from the relay is z-up (x forward, y left). SceneKit is y-up.
@inline(__always) func scn(_ x: Double, _ y: Double, _ z: Double) -> SCNVector3 {
    SCNVector3(Float(x), Float(z), Float(-y))
}

struct SonarSceneView: UIViewRepresentable {
    var map: SonarMap?
    var pose: SonarPose?
    var cameraMode: SonarCameraMode
    var recenterToken: Int

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> SCNView {
        let v = SCNView(frame: .zero)
        v.scene = context.coordinator.scene
        v.backgroundColor = SonarPalette.background
        v.allowsCameraControl = true
        v.antialiasingMode = .multisampling4X
        v.rendersContinuously = true
        v.pointOfView = context.coordinator.cameraNode
        v.defaultCameraController.interactionMode = .orbitTurntable
        v.defaultCameraController.inertiaEnabled = true
        context.coordinator.view = v
        context.coordinator.applyCamera(mode: cameraMode, animated: false)
        return v
    }

    func updateUIView(_ v: SCNView, context: Context) {
        let c = context.coordinator
        c.update(map: map, pose: pose)
        if c.cameraMode != cameraMode || c.recenterToken != recenterToken {
            c.recenterToken = recenterToken
            c.applyCamera(mode: cameraMode, animated: true)
        }
    }

    final class Coordinator {
        let scene = SCNScene()
        let cameraNode = SCNNode()
        weak var view: SCNView?
        var cameraMode: SonarCameraMode = .orbit
        var recenterToken = 0

        private let cloudNode = SCNNode()
        private let gridNode = SCNNode()
        private let pathNode = SCNNode()
        private let hazardsNode = SCNNode()
        private let shoeNode = SCNNode()
        private let beamNode = SCNNode()

        private var pointsKey = ""
        private var pathCount = -1
        private var hazardsKey = ""
        private var gridKey = ""
        private var center = SCNVector3(0, 0, 0)
        private var extent: Float = 6

        init() {
            let cam = SCNCamera()
            cam.wantsHDR = true
            cam.bloomIntensity = 1.4
            cam.bloomThreshold = 0.45
            cam.bloomBlurRadius = 12
            cam.wantsExposureAdaptation = false
            cam.vignettingIntensity = 0.6
            cam.vignettingPower = 0.8
            cam.zNear = 0.05
            cam.zFar = 200
            cam.fieldOfView = 55
            cameraNode.camera = cam
            scene.rootNode.addChildNode(cameraNode)

            scene.background.contents = SonarPalette.background
            scene.fogStartDistance = 12
            scene.fogEndDistance = 30
            scene.fogColor = SonarPalette.background

            [gridNode, cloudNode, pathNode, hazardsNode, shoeNode].forEach(scene.rootNode.addChildNode)
            buildShoe()
            rebuildGrid(min: SIMD3(-3, -3, 0), max: SIMD3(3, 3, 0))
            shoeNode.isHidden = true
        }

        // MARK: Updates

        func update(map: SonarMap?, pose: SonarPose?) {
            guard let map else {
                if !pointsKey.isEmpty {
                    cloudNode.geometry = nil; pathNode.geometry = nil
                    hazardsNode.childNodes.forEach { $0.removeFromParentNode() }
                    pointsKey = ""; pathCount = -1; hazardsKey = ""
                }
                shoeNode.isHidden = pose == nil
                if let pose { placeShoe(pose) }
                return
            }

            let key = "\(map.deviceId)|\(map.points.count)|\(map.updatedAt?.value ?? "")"
            if key != pointsKey {
                pointsKey = key
                rebuildCloud(map.points)
                updateBounds(map)
            }
            if map.path.count != pathCount {
                pathCount = map.path.count
                rebuildPath(map.path)
            }
            let hk = map.hazards.map { "\($0.id.value):\($0.kind.rawValue):\($0.isNew ?? false)" }.joined(separator: ",")
            if hk != hazardsKey {
                hazardsKey = hk
                rebuildHazards(map.hazards)
            }
            if let p = pose ?? map.pose {
                shoeNode.isHidden = false
                placeShoe(p)
            } else {
                shoeNode.isHidden = true
            }
        }

        private func updateBounds(_ map: SonarMap) {
            var lo = SIMD3<Double>(-3, -3, 0), hi = SIMD3<Double>(3, 3, 0)
            if let r = map.room, r.min.count >= 3, r.max.count >= 3 {
                lo = SIMD3(r.min[0], r.min[1], r.min[2]); hi = SIMD3(r.max[0], r.max[1], r.max[2])
            } else if !map.points.isEmpty {
                lo = SIMD3(.infinity, .infinity, .infinity); hi = -lo
                for p in map.points where p.count >= 3 {
                    let v = SIMD3(p[0], p[1], p[2])
                    lo = pointwiseMin(lo, v); hi = pointwiseMax(hi, v)
                }
            }
            let mid = (lo + hi) / 2
            center = scn(mid.x, mid.y, 0)
            extent = Float(max(hi.x - lo.x, hi.y - lo.y, 2))
            let gk = "\(Int(lo.x.rounded(.down))),\(Int(lo.y.rounded(.down))),\(Int(hi.x.rounded(.up))),\(Int(hi.y.rounded(.up)))"
            if gk != gridKey {
                gridKey = gk
                rebuildGrid(min: SIMD3(lo.x.rounded(.down) - 1, lo.y.rounded(.down) - 1, 0),
                            max: SIMD3(hi.x.rounded(.up) + 1, hi.y.rounded(.up) + 1, 0))
            }
        }

        // MARK: Point cloud

        private func rebuildCloud(_ points: [[Double]]) {
            let valid = points.filter { $0.count >= 3 }
            guard !valid.isEmpty else { cloudNode.geometry = nil; return }
            var verts = [SCNVector3](); verts.reserveCapacity(valid.count)
            var colors = [SIMD4<Float>](); colors.reserveCapacity(valid.count)
            for p in valid {
                verts.append(scn(p[0], p[1], p[2]))
                let cls = p.count > 3 ? Int(p[3]) : 0
                let conf = p.count > 4 ? p[4] : 1
                var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
                SonarPalette.forClass(cls).getRed(&r, green: &g, blue: &b, alpha: &a)
                // Boost into HDR range so bloom makes the points glow; dimmer when less certain.
                let boost = Float(0.8 + 0.9 * max(0, min(1, conf)))
                let alpha = Float(0.35 + 0.65 * max(0, min(1, conf)))
                colors.append(SIMD4(Float(r) * boost, Float(g) * boost, Float(b) * boost, alpha))
            }
            let vSrc = SCNGeometrySource(vertices: verts)
            let cData = colors.withUnsafeBufferPointer { Data(buffer: $0) }
            let cSrc = SCNGeometrySource(data: cData, semantic: .color, vectorCount: colors.count,
                                         usesFloatComponents: true, componentsPerVector: 4,
                                         bytesPerComponent: MemoryLayout<Float>.size, dataOffset: 0,
                                         dataStride: MemoryLayout<SIMD4<Float>>.stride)
            let idx = (0..<UInt32(verts.count)).map { $0 }
            let element = SCNGeometryElement(indices: idx, primitiveType: .point)
            element.pointSize = 0.045
            element.minimumPointScreenSpaceRadius = 2.5
            element.maximumPointScreenSpaceRadius = 9
            let geo = SCNGeometry(sources: [vSrc, cSrc], elements: [element])
            let m = SCNMaterial()
            m.lightingModel = .constant
            m.diffuse.contents = UIColor.white
            m.blendMode = .add
            m.writesToDepthBuffer = false
            m.isDoubleSided = true
            geo.materials = [m]
            let isFirst = cloudNode.geometry == nil
            cloudNode.geometry = geo
            if isFirst {
                cloudNode.opacity = 0
                cloudNode.runAction(.fadeIn(duration: 0.6))
            }
        }

        // MARK: Grid

        private func rebuildGrid(min lo: SIMD3<Double>, max hi: SIMD3<Double>) {
            var verts = [SCNVector3](), idx = [UInt32](), colors = [SIMD4<Float>]()
            func line(_ a: SCNVector3, _ b: SCNVector3, _ alpha: Float) {
                idx.append(UInt32(verts.count)); verts.append(a); colors.append(SIMD4(0.3, 0.55, 0.8, alpha))
                idx.append(UInt32(verts.count)); verts.append(b); colors.append(SIMD4(0.3, 0.55, 0.8, alpha))
            }
            var x = lo.x
            while x <= hi.x + 0.001 {
                let major = abs(x.rounded() - x) < 0.01
                line(scn(x, lo.y, 0), scn(x, hi.y, 0), major ? 0.22 : 0.08); x += 0.5
            }
            var y = lo.y
            while y <= hi.y + 0.001 {
                let major = abs(y.rounded() - y) < 0.01
                line(scn(lo.x, y, 0), scn(hi.x, y, 0), major ? 0.22 : 0.08); y += 0.5
            }
            let cData = colors.withUnsafeBufferPointer { Data(buffer: $0) }
            let geo = SCNGeometry(sources: [
                SCNGeometrySource(vertices: verts),
                SCNGeometrySource(data: cData, semantic: .color, vectorCount: colors.count, usesFloatComponents: true,
                                  componentsPerVector: 4, bytesPerComponent: 4, dataOffset: 0, dataStride: 16),
            ], elements: [SCNGeometryElement(indices: idx, primitiveType: .line)])
            let m = SCNMaterial()
            m.lightingModel = .constant
            m.blendMode = .add
            m.writesToDepthBuffer = false
            geo.materials = [m]
            gridNode.geometry = geo
            gridNode.position = SCNVector3(0, -0.002, 0)
        }

        // MARK: Path

        private func rebuildPath(_ path: [[Double]]) {
            let pts = path.filter { $0.count >= 2 }
            guard pts.count >= 2 else { pathNode.geometry = nil; return }
            var verts = [SCNVector3](), idx = [UInt32](), colors = [SIMD4<Float>]()
            let n = pts.count
            for i in 0..<(n - 1) {
                // Dashed: draw the first 60% of each segment, with older segments fading out.
                let a = pts[i], b = pts[i + 1]
                let za = (a.count > 2 ? a[2] : 0) + 0.01, zb = (b.count > 2 ? b[2] : 0) + 0.01
                let mx = a[0] + (b[0] - a[0]) * 0.6, my = a[1] + (b[1] - a[1]) * 0.6, mz = za + (zb - za) * 0.6
                let age = Float(i) / Float(max(1, n - 2))
                let c = SIMD4<Float>(0.9 * (0.4 + 0.6 * age), 1.3 * (0.4 + 0.6 * age), 1.4 * (0.4 + 0.6 * age), 1)
                idx.append(UInt32(verts.count)); verts.append(scn(a[0], a[1], za)); colors.append(c)
                idx.append(UInt32(verts.count)); verts.append(scn(mx, my, mz)); colors.append(c)
            }
            let cData = colors.withUnsafeBufferPointer { Data(buffer: $0) }
            let element = SCNGeometryElement(indices: idx, primitiveType: .line)
            let geo = SCNGeometry(sources: [
                SCNGeometrySource(vertices: verts),
                SCNGeometrySource(data: cData, semantic: .color, vectorCount: colors.count, usesFloatComponents: true,
                                  componentsPerVector: 4, bytesPerComponent: 4, dataOffset: 0, dataStride: 16),
            ], elements: [element])
            let m = SCNMaterial()
            m.lightingModel = .constant
            m.blendMode = .add
            m.writesToDepthBuffer = false
            geo.materials = [m]
            pathNode.geometry = geo

            // Footstep dots on top of the dashes.
            pathNode.childNodes.forEach { $0.removeFromParentNode() }
            let dot = SCNSphere(radius: 0.025)
            let dm = SCNMaterial(); dm.lightingModel = .constant
            dm.diffuse.contents = UIColor(white: 1, alpha: 0.9); dm.emission.contents = UIColor(red: 0.7, green: 1, blue: 1, alpha: 1)
            dot.materials = [dm]
            for p in pts.suffix(400) {
                let node = SCNNode(geometry: dot)
                node.position = scn(p[0], p[1], (p.count > 2 ? p[2] : 0) + 0.01)
                pathNode.addChildNode(node)
            }
        }

        // MARK: Hazards

        private func rebuildHazards(_ hazards: [SonarHazard]) {
            hazardsNode.childNodes.forEach { $0.removeFromParentNode() }
            for h in hazards {
                let color = h.flaggedNew ? SonarPalette.newHazard : SonarPalette.hazard
                let base = scn(h.x, h.y, h.z ?? 0)
                let pin = SCNNode()
                pin.position = base

                let height: CGFloat = 0.45
                let stick = SCNCylinder(radius: 0.006, height: height)
                stick.materials = [glow(color, alpha: 0.8)]
                let stickNode = SCNNode(geometry: stick)
                stickNode.position = SCNVector3(0, Float(height / 2), 0)
                pin.addChildNode(stickNode)

                let ball = SCNSphere(radius: 0.05)
                ball.materials = [glow(color, alpha: 1, intensity: 2.2)]
                let ballNode = SCNNode(geometry: ball)
                ballNode.position = SCNVector3(0, Float(height), 0)
                let pulse = SCNAction.sequence([.scale(to: 1.15, duration: 1.6), .scale(to: 1.0, duration: 1.6)])  // slow breath, no blink
                pulse.timingMode = .easeInEaseOut
                ballNode.runAction(.repeatForever(pulse))
                pin.addChildNode(ballNode)

                // Ground ring showing the hazard footprint, slowly widening and fading (well under 1 Hz).
                let r = CGFloat(max(0.12, (h.sizeM ?? 0.3) / 2))
                let ring = SCNTorus(ringRadius: r, pipeRadius: 0.008)
                ring.materials = [glow(color, alpha: 0.9)]
                let ringNode = SCNNode(geometry: ring)
                ringNode.position = SCNVector3(0, 0.01, 0)
                let ping = SCNAction.group([
                    .sequence([.scale(to: 0.8, duration: 0), .scale(to: 1.2, duration: 3.2)]),
                    .sequence([.fadeOpacity(to: 0.8, duration: 0), .fadeOpacity(to: 0.25, duration: 3.2)]),
                ])
                ringNode.runAction(.repeatForever(ping))
                pin.addChildNode(ringNode)

                if h.flaggedNew {
                    let star = SCNTorus(ringRadius: r * 1.5, pipeRadius: 0.005)
                    star.materials = [glow(.white, alpha: 0.7)]
                    let starNode = SCNNode(geometry: star)
                    starNode.position = SCNVector3(0, 0.015, 0)
                    starNode.runAction(.repeatForever(.rotateBy(x: 0, y: .pi * 2, z: 0, duration: 4)))
                    pin.addChildNode(starNode)
                }

                let label = (h.flaggedNew ? "NEW · " : "") + h.displayLabel
                pin.addChildNode(textNode(label, color: color, y: Float(height) + 0.1))
                hazardsNode.addChildNode(pin)
            }
        }

        private func textNode(_ s: String, color: UIColor, y: Float) -> SCNNode {
            let text = SCNText(string: s, extrusionDepth: 0)
            text.font = UIFont.systemFont(ofSize: 10, weight: .semibold)
            text.flatness = 0.2
            text.materials = [glow(color, alpha: 1, intensity: 1.2)]
            let node = SCNNode(geometry: text)
            let (minB, maxB) = text.boundingBox
            node.pivot = SCNMatrix4MakeTranslation((maxB.x - minB.x) / 2 + minB.x, minB.y, 0)
            node.scale = SCNVector3(0.012, 0.012, 0.012)
            let holder = SCNNode()
            holder.position = SCNVector3(0, y, 0)
            holder.constraints = [SCNBillboardConstraint()]
            holder.addChildNode(node)
            return holder
        }

        private func glow(_ color: UIColor, alpha: CGFloat, intensity: CGFloat = 1.4) -> SCNMaterial {
            let m = SCNMaterial()
            m.lightingModel = .constant
            m.diffuse.contents = color.withAlphaComponent(alpha)
            m.emission.contents = color
            m.emission.intensity = intensity
            m.transparency = alpha
            m.isDoubleSided = true
            return m
        }

        // MARK: Shoe + sonar beam

        private func buildShoe() {
            let body = SCNCapsule(capRadius: 0.045, height: 0.28)
            body.materials = [glow(UIColor(white: 0.95, alpha: 1), alpha: 0.95, intensity: 0.8)]
            let bodyNode = SCNNode(geometry: body)
            bodyNode.eulerAngles = SCNVector3(0, 0, Float.pi / 2)   // capsule along +x (toe forward)
            bodyNode.position = SCNVector3(0, 0.045, 0)
            shoeNode.addChildNode(bodyNode)

            let toe = SCNSphere(radius: 0.022)
            toe.materials = [glow(SonarPalette.floor, alpha: 1, intensity: 2.5)]
            let toeNode = SCNNode(geometry: toe)
            toeNode.position = SCNVector3(0.15, 0.06, 0)
            shoeNode.addChildNode(toeNode)

            // Beam: apex at the toe, opening forward. 15° half-angle, ~2 m long.
            let length: CGFloat = 2.0
            let cone = SCNCone(topRadius: length * tan(15 * .pi / 180), bottomRadius: 0, height: length)
            let m = SCNMaterial()
            m.lightingModel = .constant
            m.diffuse.contents = SonarPalette.floor.withAlphaComponent(0.12)
            m.emission.contents = SonarPalette.floor
            m.emission.intensity = 0.25
            m.transparency = 0.14
            m.blendMode = .add
            m.isDoubleSided = true
            m.writesToDepthBuffer = false
            cone.materials = [m]
            let coneNode = SCNNode(geometry: cone)
            coneNode.eulerAngles = SCNVector3(0, 0, -Float.pi / 2)  // +y -> +x
            coneNode.position = SCNVector3(Float(length / 2), 0, 0)
            beamNode.addChildNode(coneNode)
            beamNode.position = SCNVector3(0.15, 0.06, 0)
            shoeNode.addChildNode(beamNode)

            let breathe = SCNAction.sequence([.fadeOpacity(to: 1, duration: 2), .fadeOpacity(to: 0.75, duration: 2)])  // seizure-safe: slow, shallow
            coneNode.runAction(.repeatForever(breathe))

            // Sonar ping: one ring travels down the beam every 1.2 s (Steady: no fast repeating light).
            let ring = SCNTorus(ringRadius: 0.05, pipeRadius: 0.004)
            ring.materials = [glow(SonarPalette.floor, alpha: 0.9, intensity: 2)]
            let ringNode = SCNNode(geometry: ring)
            ringNode.eulerAngles = SCNVector3(0, 0, Float.pi / 2)
            beamNode.addChildNode(ringNode)
            let travel = SCNAction.customAction(duration: 1.2) { node, t in
                let f = Float(t / 1.2)
                let d = Float(length) * f
                node.position = SCNVector3(d, 0, 0)
                let s = max(0.05, d * Float(tan(15 * Double.pi / 180)) / 0.05)
                node.scale = SCNVector3(s, 1, s)
                node.opacity = CGFloat(0.8 * (1 - f))
            }
            ringNode.runAction(.repeatForever(travel))

            let light = SCNLight()
            light.type = .omni
            light.color = SonarPalette.floor
            light.intensity = 300
            light.attenuationEndDistance = 1.2
            let lightNode = SCNNode(); lightNode.light = light
            lightNode.position = SCNVector3(0.2, 0.1, 0)
            shoeNode.addChildNode(lightNode)
        }

        private func placeShoe(_ p: SonarPose) {
            SCNTransaction.begin()
            SCNTransaction.animationDuration = 0.25
            shoeNode.position = scn(p.x, p.y, p.z)
            shoeNode.eulerAngles = SCNVector3(0, Float((p.yawDeg ?? 0) * .pi / 180), 0)
            beamNode.eulerAngles = SCNVector3(0, 0, Float(((p.pitchDeg ?? 0) - 15) * .pi / 180))
            SCNTransaction.commit()
        }

        // MARK: Camera

        func applyCamera(mode: SonarCameraMode, animated: Bool) {
            cameraMode = mode
            let d = max(extent, 3)
            SCNTransaction.begin()
            SCNTransaction.animationDuration = animated ? 0.8 : 0
            SCNTransaction.animationTimingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
            switch mode {
            case .orbit:
                cameraNode.position = SCNVector3(center.x - d * 0.75, d * 0.85, center.z + d * 0.95)
                cameraNode.look(at: SCNVector3(center.x, 0.3, center.z), up: SCNVector3(0, 1, 0), localFront: SCNVector3(0, 0, -1))
            case .top:
                cameraNode.position = SCNVector3(center.x, d * 1.45, center.z + 0.001)
                cameraNode.look(at: SCNVector3(center.x, 0, center.z), up: SCNVector3(0, 0, -1), localFront: SCNVector3(0, 0, -1))
            }
            SCNTransaction.commit()
            if let v = view {
                v.pointOfView = cameraNode
                v.defaultCameraController.target = SCNVector3(center.x, mode == .top ? 0 : 0.3, center.z)
                v.defaultCameraController.interactionMode = mode == .top ? .pan : .orbitTurntable
            }
        }
    }
}

import SceneKit
import SwiftUI
import UIKit
import simd

/// Phase of a fall replay frame, for colours. Steady brand: no red, the impact is amber, nothing flashes.
enum FallPhase {
    case before, falling, impact, after

    var uiColor: UIColor {
        switch self {
        case .before: UIColor(hex: 0xA99BE6)      // soft Purple Day
        case .falling: UIColor(hex: 0xC9C7E3)     // Haze lavender
        case .impact: UIColor(hex: 0xE8A317)      // Amber
        case .after: UIColor(hex: 0x3FB3A4)       // Settle Teal
        }
    }
    var color: Color { Color(uiColor) }

    var title: String {
        switch self {
        case .before: "Before"
        case .falling: "Falling"
        case .impact: "Impact"
        case .after: "After"
        }
    }
}

/// A neutral figure standing on a floor, rotated about its feet by the device's rotation (pendant on the
/// chest ~ torso). With `trail`, the head's path is drawn as dots coloured by phase.
struct FallFigureView: UIViewRepresentable {
    /// Rotation since the start, SceneKit frame (y up). Identity = standing.
    var rotation: simd_quatf
    var tint: UIColor = FallPhase.before.uiColor
    var trail: [(rotation: simd_quatf, phase: FallPhase)] = []

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> SCNView {
        let v = SCNView(frame: .zero)
        v.scene = context.coordinator.scene
        v.backgroundColor = SonarPalette.background
        v.allowsCameraControl = true
        v.antialiasingMode = .multisampling4X
        v.pointOfView = context.coordinator.camera
        v.defaultCameraController.interactionMode = .orbitTurntable
        v.defaultCameraController.target = SCNVector3(0, 0.7, 0)
        return v
    }

    func updateUIView(_ v: SCNView, context: Context) {
        context.coordinator.update(rotation: rotation, tint: tint, trail: trail)
    }

    final class Coordinator {
        let scene = SCNScene()
        let camera = SCNNode()
        let pivot = SCNNode()            // at the feet
        private let trailNode = SCNNode()
        private var bodyMaterial = SCNMaterial()
        private var trailKey = 0
        static let headHeight: Float = 1.62

        init() {
            let cam = SCNCamera()
            cam.fieldOfView = 45
            cam.zNear = 0.05
            camera.camera = cam
            camera.position = SCNVector3(2.6, 1.9, 3.2)
            camera.look(at: SCNVector3(0, 0.6, 0))
            scene.rootNode.addChildNode(camera)

            let ambient = SCNNode()
            ambient.light = SCNLight()
            ambient.light?.type = .ambient
            ambient.light?.intensity = 500
            scene.rootNode.addChildNode(ambient)
            let key = SCNNode()
            key.light = SCNLight()
            key.light?.type = .directional
            key.light?.intensity = 800
            key.eulerAngles = SCNVector3(-0.9, 0.6, 0)
            scene.rootNode.addChildNode(key)

            // Floor: a dim teal grid, 4 x 4 m.
            let grid = SCNNode()
            let line = SCNMaterial()
            line.diffuse.contents = SonarPalette.floor.withAlphaComponent(0.25)
            line.lightingModel = .constant
            for i in -8...8 {
                let d = Float(i) * 0.25
                for horizontal in [true, false] {
                    let b = SCNBox(width: horizontal ? 4 : 0.006, height: 0.002, length: horizontal ? 0.006 : 4, chamferRadius: 0)
                    b.materials = [line]
                    let n = SCNNode(geometry: b)
                    n.position = horizontal ? SCNVector3(0, 0, d) : SCNVector3(d, 0, 0)
                    grid.addChildNode(n)
                }
            }
            scene.rootNode.addChildNode(grid)

            bodyMaterial.diffuse.contents = FallPhase.before.uiColor
            bodyMaterial.lightingModel = .physicallyBased
            bodyMaterial.roughness.contents = 0.6
            func part(_ g: SCNGeometry, _ p: SCNVector3) {
                g.materials = [bodyMaterial]
                let n = SCNNode(geometry: g)
                n.position = p
                pivot.addChildNode(n)
            }
            part(SCNCapsule(capRadius: 0.07, height: 0.86), SCNVector3(-0.1, 0.43, 0))     // legs
            part(SCNCapsule(capRadius: 0.07, height: 0.86), SCNVector3(0.1, 0.43, 0))
            part(SCNCapsule(capRadius: 0.16, height: 0.62), SCNVector3(0, 1.15, 0))        // torso
            part(SCNSphere(radius: 0.11), SCNVector3(0, Self.headHeight - 0.06, 0))         // head
            part(SCNCapsule(capRadius: 0.05, height: 0.62), SCNVector3(-0.25, 1.12, 0))    // arms
            part(SCNCapsule(capRadius: 0.05, height: 0.62), SCNVector3(0.25, 1.12, 0))
            // The device on the chest, so it is clear what is being tracked.
            let tag = SCNBox(width: 0.07, height: 0.09, length: 0.025, chamferRadius: 0.01)
            let tagMat = SCNMaterial()
            tagMat.diffuse.contents = UIColor(hex: 0xE8A317)
            tag.materials = [tagMat]
            let tagNode = SCNNode(geometry: tag)
            tagNode.position = SCNVector3(0, 1.25, 0.17)
            pivot.addChildNode(tagNode)
            scene.rootNode.addChildNode(pivot)
            scene.rootNode.addChildNode(trailNode)
        }

        func update(rotation: simd_quatf, tint: UIColor, trail: [(rotation: simd_quatf, phase: FallPhase)]) {
            pivot.simdOrientation = rotation
            // Lying down: lift by the body's half thickness so it rests on the floor, not in it.
            let up = rotation.act(SIMD3<Float>(0, 1, 0))
            pivot.simdPosition = SIMD3<Float>(0, 0.14 * (1 - max(0, up.y)), 0)
            bodyMaterial.diffuse.contents = tint

            let key = trail.count
            guard key != trailKey else { return }
            trailKey = key
            trailNode.childNodes.forEach { $0.removeFromParentNode() }
            let dot = SCNSphere(radius: 0.022)
            var mats: [FallPhase: SCNMaterial] = [:]
            for (i, p) in trail.enumerated() where i % 2 == 0 {
                let m = mats[p.phase] ?? {
                    let m = SCNMaterial()
                    m.diffuse.contents = p.phase.uiColor
                    m.lightingModel = .constant
                    mats[p.phase] = m
                    return m
                }()
                let g = dot.copy() as! SCNSphere
                g.materials = [m]
                let n = SCNNode(geometry: g)
                n.simdPosition = p.rotation.act(SIMD3<Float>(0, Self.headHeight, 0))
                trailNode.addChildNode(n)
            }
        }
    }
}

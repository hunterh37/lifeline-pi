import Charts
import SwiftUI
import simd

/// Loads the relay's fall clip for an alert and replays it in 3D, with |a| over time and a summary.
struct FallReplayView: View {
    let alert: LifeAlert
    var autoplay = true
    var compact = false

    @State private var clip: FallClip?
    @State private var frames: [FallClip.Frame] = []
    @State private var failed: String?
    @State private var t: Double = 0
    @State private var playing = false
    @State private var slow = true

    var body: some View {
        Group {
            if !frames.isEmpty, let clip {
                content(clip)
            } else if let failed {
                Label(failed, systemImage: "waveform.path.badge.minus")
                    .font(Brand.body(15)).foregroundStyle(Brand.muted)
                    .frame(maxWidth: .infinity, minHeight: 80)
            } else {
                ProgressView("Loading the fall replay…").frame(maxWidth: .infinity, minHeight: 120)
            }
        }
        .task(id: alert.motion) { await load() }
        .task(id: playing) { await play() }
    }

    // MARK: Layout

    @ViewBuilder private func content(_ clip: FallClip) -> some View {
        let f = frame(at: t)
        VStack(alignment: .leading, spacing: 12) {
            ZStack(alignment: .topLeading) {
                FallFigureView(rotation: f.rotation.sceneKit, tint: phase(f.t).uiColor, trail: trail(upTo: t))
                    .frame(height: compact ? 260 : 340)
                    .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                HStack(spacing: 8) {
                    PhaseChip(phase: phase(f.t))
                    Text(String(format: "%+.2f s", f.t)).font(.system(.caption, design: .rounded).monospacedDigit())
                        .foregroundStyle(.white.opacity(0.85))
                    Text(String(format: "tilt %.0f°", f.tilt)).font(.system(.caption, design: .rounded).monospacedDigit())
                        .foregroundStyle(.white.opacity(0.85))
                    if alert.isSimulated {
                        Text("SIMULATED").font(.system(.caption2, design: .rounded).weight(.semibold))
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(.white.opacity(0.15), in: Capsule()).foregroundStyle(.white)
                    }
                }
                .padding(10)
            }
            controls
            accelChart
            summary(clip.summary)
            Text("The figure turns with the device on the chest; it is not a camera view of the body. "
                 + "A dropped pendant can look the same.")
                .font(Brand.body(12, relativeTo: .caption)).foregroundStyle(Brand.muted)
        }
    }

    private var controls: some View {
        HStack(spacing: 12) {
            Button {
                if t >= (frames.last?.t ?? 0) - 0.01 { t = frames.first?.t ?? 0 }
                playing.toggle()
            } label: {
                Image(systemName: playing ? "pause.fill" : "play.fill").frame(width: 28, height: 28)
            }
            .buttonStyle(.borderedProminent).tint(Brand.purple)
            .keyboardShortcut(.space, modifiers: [])
            Slider(value: $t, in: (frames.first?.t ?? 0)...(frames.last?.t ?? 1)) { editing in
                if editing { playing = false }
            }
            .tint(Brand.purple)
            Toggle(isOn: $slow) { Text("Slow-mo").font(Brand.body(14)) }
                .help("Slows to a third around the impact (1 s before to 1.5 s after)")
                .toggleStyle(.button).tint(Brand.purple)
        }
    }

    private var accelChart: some View {
        Chart {
            ForEach(Array(frames.enumerated()), id: \.offset) { _, f in
                LineMark(x: .value("s", f.t), y: .value("g", f.a))
                    .foregroundStyle(Brand.purple)
                    .interpolationMethod(.linear)
            }
            RuleMark(x: .value("now", t)).foregroundStyle(Brand.amber)
            RuleMark(y: .value("1 g", 1)).foregroundStyle(Brand.muted.opacity(0.35))
                .lineStyle(StrokeStyle(lineWidth: 1, dash: [3, 3]))
        }
        .chartXAxisLabel("seconds from impact")
        .chartYAxisLabel("|a| (g)")
        .frame(height: compact ? 90 : 120)
    }

    private func summary(_ s: AlertMotionSummary) -> some View {
        let cells: [(String, String)] = [
            ("Impact", s.peakG.map { String(format: "%.1f g", $0) } ?? "–"),
            ("Free fall", s.freefallS.map { $0 > 0 ? String(format: "%.2f s", $0) : "none" } ?? "–"),
            ("Drop (rough)", s.dropMRough.map { String(format: "%.1f m", $0) } ?? "–"),
            ("Ended", (s.posture ?? "–").capitalized + (s.finalTiltDeg.map { String(format: " · %.0f°", $0) } ?? "")),
            ("After", s.stillAfter == true ? "Still" : s.stillAfter == false ? "Moving" : "–"),
            ("Fastest turn", s.peakRotationDps.map { String(format: "%.0f °/s", $0) } ?? "–"),
        ]
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: 110), spacing: 10)], alignment: .leading, spacing: 10) {
            ForEach(cells, id: \.0) { c in
                VStack(alignment: .leading, spacing: 2) {
                    BrandLabel(c.0)
                    Text(c.1).font(Brand.semibold(17)).foregroundStyle(Brand.ink)
                }
            }
        }
    }

    // MARK: Data

    private func load() async {
        guard alert.motion != nil else {
            failed = alert.kind == .fall
                ? "No motion replay: the device was not streaming when it fell."
                : "Replays are recorded for falls only."
            return
        }
        do {
            let c = try await APIClient.shared.alertMotion(alert.id)
            clip = c
            frames = c.parsed
            failed = frames.isEmpty ? "The replay came back empty." : nil
            t = frames.first?.t ?? 0
            if autoplay { playing = true }
        } catch {
            failed = "Couldn't load the replay from the relay."
        }
    }

    private func play() async {
        guard playing, let end = frames.last?.t else { return }
        var last = Date()
        while playing && !Task.isCancelled {
            try? await Task.sleep(for: .milliseconds(33))
            let now = Date()
            let dt = now.timeIntervalSince(last)
            last = now
            // Slow motion only around the fall itself, so the quiet parts don't drag.
            t = min(end, t + (slow && t > -1.0 && t < 1.5 ? dt * 0.3 : dt))
            if t >= end { playing = false }
        }
    }

    private func frame(at time: Double) -> FallClip.Frame {
        guard let i = frames.lastIndex(where: { $0.t <= time }) else { return frames.first! }
        guard i + 1 < frames.count else { return frames[i] }
        let a = frames[i], b = frames[i + 1]
        let u = (time - a.t) / max(1e-6, b.t - a.t)
        return .init(t: time, a: a.a + (b.a - a.a) * u, rotation: simd_slerp(a.rotation, b.rotation, u),
                     tilt: a.tilt + (b.tilt - a.tilt) * u)
    }

    private func phase(_ time: Double) -> FallPhase {
        let ff = max(clip?.summary.freefallS ?? 0, 0.4)
        if time < -ff { return .before }
        if time < 0 { return .falling }
        if time < 0.3 { return .impact }
        return .after
    }

    private func trail(upTo time: Double) -> [(rotation: simd_quatf, phase: FallPhase)] {
        frames.filter { $0.t <= time && $0.t >= -2 }.map { ($0.rotation.sceneKit, phase($0.t)) }
    }
}

struct PhaseChip: View {
    let phase: FallPhase
    var body: some View {
        Text(phase.title.uppercased())
            .font(.system(.caption2, design: .rounded).weight(.semibold)).tracking(0.8)
            .padding(.horizontal, 8).padding(.vertical, 3)
            .background(phase.color, in: Capsule())
            .foregroundStyle(Brand.indigo)
    }
}

/// Shown on top of everything when a fall alert arrives: the replay plus the response buttons.
struct FallMomentSheet: View {
    @EnvironmentObject var store: AlertStore
    @Environment(\.dismiss) private var dismiss
    let alertID: String

    var alert: LifeAlert? { store.alerts.first { $0.id == alertID } }

    var body: some View {
        NavigationStack {
            ScrollView {
                if let alert {
                    VStack(alignment: .leading, spacing: 16) {
                        HStack {
                            Label(alert.kind.title, systemImage: alert.kind.symbol)
                                .font(Brand.display(26, relativeTo: .title2)).foregroundStyle(Brand.amber)
                            Spacer()
                            StatusPill(status: alert.status)
                        }
                        Text("\(alert.deviceId) · \(alert.createdAt.formatted(date: .omitted, time: .standard))")
                            .font(Brand.body(15)).foregroundStyle(Brand.muted)
                        if alert.motion == nil {
                            Label("Waiting for the motion replay from the relay…", systemImage: "hourglass")
                                .font(Brand.body(15)).foregroundStyle(Brand.muted)
                        } else {
                            FallReplayView(alert: alert)
                        }
                        if alert.status == .open {
                            Button { Task { await store.acknowledge(alert) } } label: { Text("I'm on it") }
                                .buttonStyle(PillButton(fill: Brand.amber, text: Brand.indigo))
                        }
                    }
                    .padding()
                }
            }
            .background(Brand.page)
            .navigationTitle("Fall")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
        }
    }
}

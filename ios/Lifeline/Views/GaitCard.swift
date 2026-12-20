import SwiftUI

/// Walking health from the shoe: speed, cadence, stride, rhythm and a fall-risk screening band.
/// Steady style: no red, nothing blinks; "elevated" is amber plus words, "low" is teal.
struct GaitCard: View {
    let gait: SonarGait
    @State private var expanded = false

    private var riskColor: Color {
        switch gait.risk {
        case "low": Color(SonarPalette.floor)
        case "elevated": Brand.amber
        default: Color(SonarPalette.low)
        }
    }

    private var riskTitle: String {
        switch gait.risk {
        case "low": "Low fall risk"
        case "elevated": "Elevated fall risk"
        default: "Moderate fall risk"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button { withAnimation(.easeInOut(duration: 0.3)) { expanded.toggle() } } label: {
                HStack(spacing: 8) {
                    Image(systemName: "figure.walk").foregroundStyle(riskColor)
                    Text(riskTitle).font(Brand.semibold(16, relativeTo: .subheadline))
                    Spacer()
                    Text("WALKING").font(.system(.caption2, design: .rounded).weight(.medium)).tracking(1.4)
                        .foregroundStyle(.secondary)
                    Image(systemName: expanded ? "chevron.up" : "chevron.down").font(.caption2).foregroundStyle(.secondary)
                }
            }
            .buttonStyle(.plain)

            HStack(spacing: 0) {
                metric(gait.speedMps.map { String(format: "%.2f", $0) } ?? "–", "m/s speed")
                metric(gait.cadenceSpm.map { String(format: "%.0f", $0) } ?? "–", "steps/min")
                metric(gait.strideM.map { String(format: "%.2f m", $0) } ?? "–", "stride")
                metric(gait.strideCvPct.map { String(format: "%.1f%%", $0) } ?? "–", "rhythm var.")
                metric("\(gait.warnings ?? 0)", "warned")
            }

            if expanded {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(gait.reasons ?? [], id: \.self) { r in
                        Label(r, systemImage: "circle.fill").font(Brand.body(14, relativeTo: .footnote))
                            .labelStyle(BulletLabelStyle(color: riskColor))
                    }
                    Text("Screening indicator from walking speed (under 0.8 m/s) and stride rhythm (over 4 %), not a diagnosis.")
                        .font(Brand.body(12, relativeTo: .caption)).foregroundStyle(.secondary)
                }
                .transition(.opacity)
            }
        }
        .padding(12)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 16))
        .overlay(alignment: .leading) {
            RoundedRectangle(cornerRadius: 2).fill(riskColor).frame(width: 4).padding(.vertical, 12)
        }
        .accessibilityElement(children: .combine)
    }

    private func metric(_ value: String, _ label: String) -> some View {
        VStack(spacing: 2) {
            Text(value).font(.system(.subheadline, design: .rounded).weight(.semibold).monospacedDigit())
                .contentTransition(.numericText())
            Text(label).font(.caption2).foregroundStyle(.secondary).lineLimit(1).minimumScaleFactor(0.8)
        }
        .frame(maxWidth: .infinity)
    }
}

private struct BulletLabelStyle: LabelStyle {
    let color: Color
    func makeBody(configuration: Configuration) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Circle().fill(color).frame(width: 5, height: 5)
            configuration.title
        }
    }
}

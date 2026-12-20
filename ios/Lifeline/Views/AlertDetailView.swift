import MapKit
import SwiftUI

struct AlertDetailView: View {
    @EnvironmentObject var store: AlertStore
    let alertID: String
    @State private var note = ""

    var alert: LifeAlert? { store.alerts.first { $0.id == alertID } }

    var body: some View {
        if let alert {
            List {
                Section {
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Label(alert.kind.title, systemImage: alert.kind.symbol)
                                .font(Brand.display(26, relativeTo: .title2))
                                .foregroundStyle(alert.status == .open ? Brand.amber : Brand.ink)
                            Spacer()
                            StatusPill(status: alert.status)
                        }
                        Text(alert.createdAt.formatted(date: .abbreviated, time: .standard))
                            .font(Brand.body(15, relativeTo: .subheadline)).foregroundStyle(Brand.muted)
                        if alert.status == .open { ElapsedRing(since: alert.createdAt) }
                    }
                    .padding(.vertical, 6)
                }
                .listRowBackground(Brand.card)
                if alert.kind == .fall {
                    Section {
                        FallReplayView(alert: alert, autoplay: false, compact: true).padding(.vertical, 6)
                    } header: { BrandLabel(alert.isSimulated ? "How it happened · simulated" : "How it happened") }
                    .listRowBackground(Brand.card)
                }
                Section {
                    LabeledContent("Device", value: alert.deviceId)
                    if let g = alert.peakG { LabeledContent("Impact", value: String(format: "%.1f g", g)) }
                    if let b = alert.batteryPct { LabeledContent("Battery", value: "\(b)%") }
                    if let who = alert.acknowledgedBy { LabeledContent("Responder", value: who) }
                    if let n = alert.resolvedNote, !n.isEmpty { LabeledContent("Note", value: n) }
                } header: { BrandLabel("Details") }
                .listRowBackground(Brand.card)
                .font(Brand.body(17))
                if let lat = alert.lat, let lon = alert.lon {
                    let coord = CLLocationCoordinate2D(latitude: lat, longitude: lon)
                    Section {
                        Map(initialPosition: .region(.init(center: coord, latitudinalMeters: 400, longitudinalMeters: 400))) {
                            Marker(alert.deviceId, coordinate: coord).tint(Brand.amber)
                        }
                        .frame(height: 200)
                    } header: { BrandLabel("Where") }
                .listRowBackground(Brand.card)
                }
                Section {
                    VStack(spacing: 10) {
                        if alert.status == .open {
                            Button {
                                Task { await store.acknowledge(alert) }
                            } label: {
                                Text("I'm on it").frame(maxWidth: .infinity)
                            }
                            .buttonStyle(PillButton(fill: Brand.amber, text: Brand.indigo))
                        }
                        Link(destination: URL(string: "tel://911")!) {
                            Label("Call 911", systemImage: "phone.fill").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(PillButton(fill: .clear, text: Brand.ink, outline: Brand.muted))
                    }
                    .listRowSeparator(.hidden)
                    if alert.status != .resolved {
                        TextField("What happened? (optional)", text: $note).font(Brand.body(17))
                        Button { Task { await store.resolve(alert, note: note) } } label: {
                            Text("Mark as settled").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(PillButton(fill: Brand.teal, text: .white))
                        .listRowSeparator(.hidden)
                    }
                } header: { BrandLabel("Respond") }
                .listRowBackground(Brand.card)
            }
            .brandPage()
            .navigationTitle("Alert")
            .navigationBarTitleDisplayMode(.inline)
        } else {
            ContentUnavailableView("Alert not found", systemImage: "questionmark")
        }
    }
}

/// Steady elapsed-time ring: fills toward 5 minutes, updates once a second, never pulses.
struct ElapsedRing: View {
    let since: Date
    private let span: TimeInterval = 300

    var body: some View {
        TimelineView(.periodic(from: .now, by: 1)) { ctx in
            let t = max(0, ctx.date.timeIntervalSince(since))
            HStack(spacing: 16) {
                ZStack {
                    Circle().stroke(Brand.rule, lineWidth: 6)
                    Circle().trim(from: 0, to: min(1, t / span))
                        .stroke(Brand.amber, style: StrokeStyle(lineWidth: 6, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                    Text(String(format: "%02d:%02d", Int(t) / 60, Int(t) % 60))
                        .font(Brand.display(20, relativeTo: .title3).monospacedDigit())
                        .foregroundStyle(Brand.ink)
                }
                .frame(width: 84, height: 84)
                VStack(alignment: .leading, spacing: 4) {
                    BrandLabel("Since the alert")
                    Text(t < span ? "Nobody has said they're on it yet." : "Over 5 minutes. Call 911 if nobody is with them.")
                        .font(Brand.body(15, relativeTo: .subheadline)).foregroundStyle(Brand.ink)
                }
            }
            .accessibilityElement(children: .combine)
        }
    }
}

/// Rounded full-width button from the Steady key screens. Press state dims slightly, no flash.
struct PillButton: ButtonStyle {
    var fill: Color
    var text: Color
    var outline: Color? = nil

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(Brand.semibold(18, relativeTo: .headline))
            .foregroundStyle(text)
            .padding(.vertical, 14)
            .frame(maxWidth: .infinity)
            .background(fill, in: Capsule())
            .overlay { if let outline { Capsule().stroke(outline, lineWidth: 1) } }
            .opacity(configuration.isPressed ? 0.8 : 1)
            .contentShape(Capsule())
    }
}

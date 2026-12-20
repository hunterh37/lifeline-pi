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
                    HStack {
                        Image(systemName: alert.kind.symbol).font(.largeTitle).foregroundStyle(.red)
                        VStack(alignment: .leading) {
                            Text(alert.kind.title).font(.title2.bold())
                            Text(alert.createdAt.formatted(date: .abbreviated, time: .standard))
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        StatusPill(status: alert.status)
                    }
                }
                Section("Details") {
                    LabeledContent("Device", value: alert.deviceId)
                    if let g = alert.peakG { LabeledContent("Impact", value: String(format: "%.1f g", g)) }
                    if let b = alert.batteryPct { LabeledContent("Battery", value: "\(b)%") }
                    if let who = alert.acknowledgedBy { LabeledContent("Responder", value: who) }
                    if let n = alert.resolvedNote, !n.isEmpty { LabeledContent("Note", value: n) }
                }
                if let lat = alert.lat, let lon = alert.lon {
                    let coord = CLLocationCoordinate2D(latitude: lat, longitude: lon)
                    Section("Location") {
                        Map(initialPosition: .region(.init(center: coord, latitudinalMeters: 400, longitudinalMeters: 400))) {
                            Marker(alert.deviceId, coordinate: coord).tint(.red)
                        }
                        .frame(height: 200)
                    }
                }
                Section("Respond") {
                    if alert.status == .open {
                        Button {
                            Task { await store.acknowledge(alert) }
                        } label: {
                            Label("I'm on it", systemImage: "figure.run").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent).tint(.orange)
                    }
                    Link(destination: URL(string: "tel://911")!) {
                        Label("Call 911", systemImage: "phone.fill").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent).tint(.red)
                    if alert.status != .resolved {
                        TextField("What happened? (optional)", text: $note)
                        Button("Mark resolved") { Task { await store.resolve(alert, note: note) } }
                    }
                }
            }
            .navigationTitle("Alert")
            .navigationBarTitleDisplayMode(.inline)
        } else {
            ContentUnavailableView("Alert not found", systemImage: "questionmark")
        }
    }
}

import SwiftUI

struct AlertsView: View {
    @EnvironmentObject var store: AlertStore

    var body: some View {
        NavigationStack {
            List {
                if let err = store.lastError {
                    Label(err, systemImage: "wifi.exclamationmark").foregroundStyle(.orange)
                }
                Section("Active") {
                    if store.openAlerts.isEmpty {
                        Label("All clear", systemImage: "checkmark.seal.fill").foregroundStyle(.green)
                    }
                    ForEach(store.openAlerts) { alert in
                        NavigationLink(value: alert.id) { AlertRow(alert: alert) }
                    }
                }
                if !store.history.isEmpty {
                    Section("History") {
                        ForEach(store.history) { alert in
                            NavigationLink(value: alert.id) { AlertRow(alert: alert) }
                        }
                    }
                }
            }
            .navigationTitle("Lifeline")
            .navigationDestination(for: String.self) { id in AlertDetailView(alertID: id) }
            .refreshable { await store.refresh() }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Circle().fill(store.connected ? .green : .gray).frame(width: 10, height: 10)
                        .accessibilityLabel(store.connected ? "Live" : "Offline")
                }
            }
        }
    }
}

struct AlertRow: View {
    let alert: LifeAlert

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: alert.kind.symbol)
                .font(.title2)
                .foregroundStyle(alert.status == .open ? .red : .secondary)
                .frame(width: 36)
            VStack(alignment: .leading, spacing: 2) {
                Text(alert.kind.title).font(.headline)
                Text("\(alert.deviceId) · \(alert.createdAt, style: .relative) ago")
                    .font(.subheadline).foregroundStyle(.secondary)
            }
            Spacer()
            StatusPill(status: alert.status)
        }
        .padding(.vertical, 4)
    }
}

struct StatusPill: View {
    let status: AlertStatus
    var color: Color {
        switch status { case .open: .red; case .acknowledged: .orange; case .resolved: .green }
    }
    var body: some View {
        Text(status.rawValue.capitalized)
            .font(.caption.bold())
            .padding(.horizontal, 8).padding(.vertical, 4)
            .background(color.opacity(0.15), in: Capsule())
            .foregroundStyle(color)
    }
}

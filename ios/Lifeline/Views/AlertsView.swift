import SwiftUI

struct AlertsView: View {
    @EnvironmentObject var store: AlertStore

    var body: some View {
        NavigationStack {
            List {
                if let err = store.lastError {
                    Label(err, systemImage: "wifi.exclamationmark").font(Brand.body(15)).foregroundStyle(Brand.ink)
                        .listRowBackground(Brand.amber.opacity(0.18))
                }
                Section {
                    if store.openAlerts.isEmpty {
                        AllCalmRow()
                    }
                    ForEach(store.openAlerts) { alert in
                        NavigationLink(value: alert.id) { AlertRow(alert: alert) }
                    }
                } header: { BrandLabel("Now") }
                .listRowBackground(Brand.card)
                if !store.history.isEmpty {
                    Section {
                        ForEach(store.history) { alert in
                            NavigationLink(value: alert.id) { AlertRow(alert: alert) }
                        }
                    } header: { BrandLabel("Earlier") }
                .listRowBackground(Brand.card)
                }
            }
            .brandPage()
            .navigationTitle("Alerts")
            .navigationBarTitleDisplayMode(.inline)
            .navigationDestination(for: String.self) { id in AlertDetailView(alertID: id) }
            .refreshable { await store.refresh() }
            .toolbar {
                ToolbarItem(placement: .principal) { LifelineLockup() }
                ToolbarItem(placement: .topBarTrailing) {
                    SteadyDot(on: store.connected)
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
                .foregroundStyle(alert.status == .open ? Brand.amber : Brand.muted)
                .frame(width: 36)
            VStack(alignment: .leading, spacing: 2) {
                Text(alert.kind.title).font(Brand.semibold(17, relativeTo: .headline)).foregroundStyle(Brand.ink)
                Text("\(alert.deviceId) · \(alert.createdAt, style: .relative) ago")
                    .font(Brand.body(15, relativeTo: .subheadline)).foregroundStyle(Brand.muted)
            }
            Spacer()
            StatusPill(status: alert.status)
        }
        .padding(.vertical, 4)
    }
}

/// Empty state: say plainly that nothing needs attention.
struct AllCalmRow: View {
    var body: some View {
        HStack(spacing: 14) {
            LifelineMark(size: 40)
            VStack(alignment: .leading, spacing: 2) {
                Text("All calm").font(Brand.display(22, relativeTo: .title3)).foregroundStyle(Brand.ink)
                Text("Nobody needs you right now.").font(Brand.body(15, relativeTo: .subheadline))
                    .foregroundStyle(Brand.muted)
            }
        }
        .padding(.vertical, 6)
        .accessibilityElement(children: .combine)
    }
}

/// Status in words and steady colour: amber = needs someone, purple = someone is on it, teal = settled.
struct StatusPill: View {
    let status: AlertStatus
    var fill: Color {
        switch status { case .open: Brand.amber; case .acknowledged: Brand.purple; case .resolved: Brand.teal }
    }
    var label: String {
        switch status { case .open: "Needs help"; case .acknowledged: "On it"; case .resolved: "Settled" }
    }
    var body: some View {
        Text(label.uppercased())
            .font(.system(.caption2, design: .rounded).weight(.semibold))
            .tracking(0.8)
            .padding(.horizontal, 9).padding(.vertical, 4)
            .background(status == .open ? fill : fill.opacity(0.14), in: Capsule())
            .foregroundStyle(status == .open ? Brand.indigo : fill)
    }
}

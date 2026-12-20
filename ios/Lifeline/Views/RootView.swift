import SwiftUI

struct RootView: View {
    enum Tab: String { case alerts, map, record, devices, settings }

    // Launch with `-initialTab map` (or alerts/devices/settings) to open a given tab, e.g. for demos and screenshots.
    @State private var tab = Tab(rawValue: UserDefaults.standard.string(forKey: "initialTab") ?? "") ?? .alerts
    @EnvironmentObject var store: AlertStore

    var body: some View {
        TabView(selection: $tab) {
            AlertsView().tabItem { Label("Alerts", systemImage: "bell.badge.fill") }.tag(Tab.alerts)
            SonarMapView().tabItem { Label("Map", systemImage: "dot.radiowaves.forward") }.tag(Tab.map)
            RecordView().tabItem { Label("Record", systemImage: "record.circle") }.tag(Tab.record)
            DevicesView().tabItem { Label("Devices", systemImage: "sensor.tag.radiowaves.forward") }.tag(Tab.devices)
            SettingsView().tabItem { Label("Settings", systemImage: "gearshape") }.tag(Tab.settings)
        }
        .tint(Brand.indigo)
        .sheet(item: Binding(get: { store.fallToShow.map(SheetID.init) }, set: { store.fallToShow = $0?.id })) { s in
            FallMomentSheet(alertID: s.id).environmentObject(store)
        }
    }

    private struct SheetID: Identifiable { let id: String }
}

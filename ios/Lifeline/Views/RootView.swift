import SwiftUI

struct RootView: View {
    enum Tab: String { case alerts, map, devices, settings }

    // Launch with `-initialTab map` (or alerts/devices/settings) to open a given tab, e.g. for demos and screenshots.
    @State private var tab = Tab(rawValue: UserDefaults.standard.string(forKey: "initialTab") ?? "") ?? .alerts

    var body: some View {
        TabView(selection: $tab) {
            AlertsView().tabItem { Label("Alerts", systemImage: "bell.badge.fill") }.tag(Tab.alerts)
            SonarMapView().tabItem { Label("Map", systemImage: "dot.radiowaves.forward") }.tag(Tab.map)
            DevicesView().tabItem { Label("Devices", systemImage: "sensor.tag.radiowaves.forward") }.tag(Tab.devices)
            SettingsView().tabItem { Label("Settings", systemImage: "gearshape") }.tag(Tab.settings)
        }
        .tint(Brand.indigo)
    }
}

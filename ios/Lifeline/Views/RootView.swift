import SwiftUI

struct RootView: View {
    var body: some View {
        TabView {
            AlertsView().tabItem { Label("Alerts", systemImage: "bell.badge.fill") }
            SonarMapView().tabItem { Label("Map", systemImage: "dot.radiowaves.forward") }
            DevicesView().tabItem { Label("Devices", systemImage: "sensor.tag.radiowaves.forward") }
            SettingsView().tabItem { Label("Settings", systemImage: "gearshape") }
        }
        .tint(.red)
    }
}

import SwiftUI

struct DevicesView: View {
    @EnvironmentObject var store: AlertStore

    var body: some View {
        NavigationStack {
            List(store.devices) { d in
                HStack {
                    Image(systemName: "sensor.tag.radiowaves.forward.fill")
                        .foregroundStyle((d.online ?? true) ? .green : .gray)
                    VStack(alignment: .leading) {
                        Text(d.deviceId).font(.headline)
                        Text("Last seen \(d.lastSeen, style: .relative) ago")
                            .font(.subheadline).foregroundStyle(.secondary)
                    }
                    Spacer()
                    if let b = d.batteryPct { Label("\(b)%", systemImage: "battery.75") }
                }
            }
            .overlay {
                if store.devices.isEmpty {
                    ContentUnavailableView("No devices yet", systemImage: "sensor.tag.radiowaves.forward",
                                           description: Text("Plug in the ESP32 (USB bridge or Wi-Fi); it checks in every 60 s."))
                }
            }
            .navigationTitle("Devices")
            .refreshable { await store.refresh() }
        }
    }
}

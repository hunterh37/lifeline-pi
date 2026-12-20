import SwiftUI

struct DevicesView: View {
    @EnvironmentObject var store: AlertStore

    var body: some View {
        NavigationStack {
            List(store.devices) { d in
                DisclosureGroup {
                    DeviceSoundControl(deviceID: d.deviceId).padding(.vertical, 4)
                } label: {
                HStack {
                    Image(systemName: "sensor.tag.radiowaves.forward.fill")
                        .foregroundStyle((d.online ?? true) ? Brand.teal : Brand.muted)
                    VStack(alignment: .leading) {
                        Text(d.deviceId).font(Brand.semibold(17, relativeTo: .headline)).foregroundStyle(Brand.ink)
                        Text("Last seen \(d.lastSeen, style: .relative) ago")
                            .font(Brand.body(15, relativeTo: .subheadline)).foregroundStyle(Brand.muted)
                    }
                    Spacer()
                    if let v = d.volume {
                        Label("\(v)%", systemImage: v == 0 ? "speaker.slash" : "speaker.wave.2")
                            .foregroundStyle(Brand.muted)
                    }
                    if let b = d.batteryPct { Label("\(b)%", systemImage: "battery.75") }
                }
                }
                .listRowBackground(Brand.card)
            }
            .overlay {
                if store.devices.isEmpty {
                    ContentUnavailableView("No devices yet", systemImage: "sensor.tag.radiowaves.forward",
                                           description: Text("Plug in the ESP32 (USB bridge or Wi-Fi); it checks in every 60 s."))
                }
            }
            .brandPage()
            .navigationTitle("Devices")
            .refreshable { await store.refresh() }
        }
    }
}

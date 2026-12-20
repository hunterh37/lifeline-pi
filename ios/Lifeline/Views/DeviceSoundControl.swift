import SwiftUI

/// Buzzer volume on the device plus a "Test sound" button. Goes through the relay, which hands it to the
/// device with its next stream batch (~0.2 s) or heartbeat; the device keeps the volume across restarts.
struct DeviceSoundControl: View {
    let deviceID: String
    @State private var volume: Double = 100
    @State private var settings: DeviceSoundSettings?
    @State private var status: String?
    @State private var busy = false
    private let api = APIClient.shared

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 10) {
                Image(systemName: volume == 0 ? "speaker.slash.fill" : volume < 40 ? "speaker.wave.1.fill" : "speaker.wave.3.fill")
                    .foregroundStyle(Brand.purple).frame(width: 26)
                Slider(value: $volume, in: 0...100, step: 5) { editing in
                    if !editing { Task { await setVolume() } }
                }
                .tint(Brand.purple)
                .accessibilityLabel("Device volume")
                Text("\(Int(volume))%").font(Brand.semibold(15).monospacedDigit()).foregroundStyle(Brand.ink)
                    .frame(width: 48, alignment: .trailing)
            }
            HStack(spacing: 10) {
                Button {
                    Task { await test() }
                } label: {
                    Label("Test sound", systemImage: "play.circle.fill")
                }
                .buttonStyle(.bordered).tint(Brand.purple).disabled(busy)
                Spacer()
                if let status {
                    Text(status).font(Brand.body(13, relativeTo: .footnote)).foregroundStyle(Brand.muted)
                }
            }
            Text("The SOS / fall countdown never goes below 25%, so the wearer can always hear it to cancel.")
                .font(Brand.body(12, relativeTo: .caption)).foregroundStyle(Brand.muted)
        }
        .task(id: deviceID) { await load() }
    }

    private func load() async {
        guard let s = try? await api.soundSettings(deviceID) else { status = "Relay unreachable"; return }
        settings = s
        if let v = s.volume ?? s.reportedVolume { volume = Double(v) }
        describe(s)
    }

    private func describe(_ s: DeviceSoundSettings) {
        if let r = s.reportedVolume, let v = s.volume, r != v { status = "Sending… device still at \(r)%" }
        else if let r = s.reportedVolume { status = "Device at \(r)%" }
        else { status = "Device hasn't reported its volume yet" }
    }

    private func setVolume(confirm: Bool = true) async {
        busy = true
        defer { busy = false }
        do {
            let s = try await api.setVolume(deviceID, Int(volume))
            settings = s
            status = "Sent \(Int(volume))%"
            guard confirm else { return }
            // The device reports its new level with a heartbeat about a second after applying it.
            try? await Task.sleep(for: .seconds(2.5))
            if let s = try? await api.soundSettings(deviceID) { describe(s) }
        } catch {
            status = "Couldn't reach the relay"
        }
    }

    private func test() async {
        busy = true
        defer { busy = false }
        if settings?.volume != Int(volume) { await setVolume(confirm: false) }
        status = (try? await api.testSound(deviceID)) != nil ? "Beeping at \(Int(volume))%…" : "Couldn't reach the relay"
    }
}

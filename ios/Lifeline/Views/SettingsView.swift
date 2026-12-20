import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var store: AlertStore
    @AppStorage("serverURL") private var serverURL = "http://localhost:8000"
    @AppStorage("caregiverName") private var caregiverName = "Caregiver"
    @AppStorage("speakWarnings") private var speakWarnings = true
    @AppStorage("streamToken") private var streamToken = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("http://host:8000", text: $serverURL)
                        .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button("Reconnect") {
                        Task { await store.refresh(); store.connectSocket() }
                    }
                    SecureField("Stream token (only if the relay sets LIFELINE_STREAM_TOKEN)", text: $streamToken)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                } header: { BrandLabel("Relay server") }
                .listRowBackground(Brand.card)
                Section {
                    TextField("Your name", text: $caregiverName)
                } header: { BrandLabel("You") }
                .listRowBackground(Brand.card)
                Section {
                    Toggle("Speak trip warnings", isOn: $speakWarnings).tint(Brand.teal)
                    Text("The phone says what is ahead, calmly, when the shoe buzzes.")
                        .font(Brand.body(13, relativeTo: .footnote)).foregroundStyle(Brand.muted)
                } header: { BrandLabel("Voice") }
                .listRowBackground(Brand.card)
                Section {
                    HStack(spacing: 12) {
                        LifelineMark(size: 36)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("EchoStep").font(Brand.display(20, relativeTo: .headline)).foregroundStyle(Brand.ink)
                            Text("Calm before, during and after.").font(Brand.body(15)).foregroundStyle(Brand.purple)
                        }
                    }
                    Text("EchoStep is a hackathon prototype and is not a certified medical alert service. Always call emergency services in a real emergency.")
                        .font(Brand.body(13, relativeTo: .footnote)).foregroundStyle(Brand.muted)
                }
                .listRowBackground(Brand.card)
            }
            .brandPage()
            .navigationTitle("Settings")
        }
    }
}

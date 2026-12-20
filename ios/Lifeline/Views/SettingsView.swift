import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var store: AlertStore
    @AppStorage("serverURL") private var serverURL = "http://localhost:8000"
    @AppStorage("caregiverName") private var caregiverName = "Caregiver"

    var body: some View {
        NavigationStack {
            Form {
                Section("Relay server") {
                    TextField("http://host:8000", text: $serverURL)
                        .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button("Reconnect") {
                        Task { await store.refresh(); store.connectSocket() }
                    }
                }
                Section("You") {
                    TextField("Your name", text: $caregiverName)
                }
                Section {
                    Text("Lifeline is a hackathon prototype and is not a certified medical alert service. Always call emergency services in a real emergency.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Settings")
        }
    }
}

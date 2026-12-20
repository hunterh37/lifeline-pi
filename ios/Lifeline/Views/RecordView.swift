import Charts
import SwiftUI

/// Record demo data and demo falls from a streaming device: live 3D pose of the device, |a| chart, live
/// labels (same set and keys as the Research Studio), markers, and a session bundle saved to
/// Documents/Lifeline Sessions. Also the device's buzzer volume and a simulated fall for demos.
struct RecordView: View {
    @EnvironmentObject var store: AlertStore
    @StateObject private var rec = RecorderStore()
    @Environment(\.horizontalSizeClass) private var hsize
    @State private var meta = SessionMeta()
    @State private var seenAlerts: Set<String> = []
    @State private var note = ""

    var body: some View {
        NavigationStack {
            ScrollView {
                if hsize == .regular {
                    HStack(alignment: .top, spacing: 16) {
                        VStack(spacing: 16) { deviceCard; sessionCard; labelsCard }.frame(maxWidth: 460)
                        VStack(spacing: 16) { liveCard; savedCard }
                    }
                    .padding()
                } else {
                    VStack(spacing: 16) { deviceCard; liveCard; sessionCard; labelsCard; savedCard }.padding()
                }
            }
            .background(Brand.page)
            .navigationTitle("Record")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        ForEach(FallDirection.allCases) { d in
                            Button("Fall \(d.title.lowercased())") { Task { await rec.demoFall(d) } }
                        }
                    } label: {
                        Label(rec.demoRunning ? "Simulating…" : "Simulate a fall", systemImage: "figure.fall")
                    }
                    .disabled(rec.demoRunning)
                    .help("Streams a SIMULATED fall from the relay's demo-pendant, then raises a fall alert. Demo only: never train on it.")
                }
            }
            .task { await rec.refreshDevices() }
            .onAppear { seenAlerts = Set(store.alerts.map(\.id)) }
            .onReceive(store.$alerts) { alerts in
                for a in alerts where !seenAlerts.contains(a.id) {
                    seenAlerts.insert(a.id)
                    rec.noteAlert(a)
                }
            }
        }
    }

    // MARK: Cards

    private var deviceCard: some View {
        Card("Device") {
            if let err = rec.lastError {
                Label(err, systemImage: "wifi.exclamationmark").font(Brand.body(14)).foregroundStyle(Brand.ink)
            }
            HStack {
                if rec.devices.isEmpty {
                    Text("No streaming devices yet").foregroundStyle(Brand.muted)
                } else {
                    Picker("Device", selection: Binding(get: { rec.deviceID ?? "" }, set: { rec.select($0) })) {
                        ForEach(rec.devices) { d in
                            Text("\(d.deviceId)\(d.imu == "simulated" ? " (simulated)" : "")").tag(d.deviceId)
                        }
                    }
                    .id(rec.devices.map(\.deviceId))     // rebuild when the list changes (Catalyst keeps a stale menu)
                    .disabled(rec.rec.accepting)
                }
                Spacer()
                SteadyDot(on: rec.connected && rec.selected?.live == true)
                Button { Task { await rec.refreshDevices() } } label: { Image(systemName: "arrow.clockwise") }
                    .help("Refresh the device list")
            }
            if let d = rec.selected {
                Text("\(d.imu ?? "IMU") · \(d.timing ?? "–") · \(d.samples ?? 0) samples · \(d.lostSamples ?? 0) lost")
                    .font(Brand.body(13, relativeTo: .footnote)).foregroundStyle(Brand.muted)
            }
            if let id = rec.deviceID, !id.isEmpty, rec.selected?.imu != "simulated" {
                Divider()
                BrandLabel("Sound on the device")
                DeviceSoundControl(deviceID: id)
            }
        }
    }

    private var liveCard: some View {
        Card("Live") {
            ZStack(alignment: .topLeading) {
                FallFigureView(rotation: rec.rotation, tint: FallPhase.before.uiColor)
                    .frame(height: hsize == .regular ? 360 : 260)
                    .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                HStack {
                    Text(String(format: "tilt %.0f°", rec.tilt))
                    Text(String(format: "peak %.1f g (10 s)", rec.peakRecent))
                }
                .font(.system(.caption, design: .rounded).monospacedDigit()).foregroundStyle(.white.opacity(0.85))
                .padding(10)
            }
            HStack {
                Button { rec.zero() } label: { Label("Zero: wearer standing", systemImage: "figure.stand") }
                    .buttonStyle(.bordered).tint(Brand.purple)
                    .help("Press while the wearer stands still: the figure takes that as upright.")
                Spacer()
            }
            Chart {
                ForEach(Array(rec.accel.enumerated()), id: \.offset) { _, p in
                    LineMark(x: .value("s", p.t), y: .value("g", p.a)).foregroundStyle(Brand.purple)
                }
                RuleMark(y: .value("1 g", 1)).foregroundStyle(Brand.muted.opacity(0.35))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [3, 3]))
            }
            .chartXAxis(.hidden)
            .chartYAxisLabel("|a| (g)")
            .chartYScale(domain: 0...max(3, rec.peakRecent))
            .frame(height: 110)
        }
    }

    private var sessionCard: some View {
        Card("Session") {
            Group {
                TextField("Participant code (P01, never a name)", text: $meta.participant)
                    .textInputAutocapitalization(.characters).autocorrectionDisabled()
                Picker("Worn as", selection: $meta.formFactor) {
                    ForEach(FormFactor.allCases) { Text($0.rawValue.capitalized).tag($0) }
                }
                .pickerStyle(.segmented)
                TextField("Where it is worn (e.g. lanyard, mid-chest)", text: $meta.placement)
                TextField("Notes (mat, spotter, …)", text: $meta.notes)
            }
            .disabled(rec.rec.accepting)
            if rec.rec.recording {
                HStack {
                    Image(systemName: "record.circle").foregroundStyle(Brand.amber)
                    Text(String(format: "%02d:%02d", Int(rec.elapsed) / 60, Int(rec.elapsed) % 60))
                        .font(Brand.display(22).monospacedDigit()).foregroundStyle(Brand.ink)
                    Text("\(rec.rec.sampleCount) samples · \(rec.rec.lost) lost · \(rec.rec.markers.count) markers")
                        .font(Brand.body(13)).foregroundStyle(Brand.muted)
                }
                Button { Task { await rec.stop() } } label: { Text("Stop and save") }
                    .buttonStyle(PillButton(fill: Brand.teal, text: .white))
            } else {
                Button { rec.start(meta: meta) } label: { Text("Start recording") }
                    .buttonStyle(PillButton(fill: Brand.amber, text: Brand.indigo))
                    .disabled(rec.selected == nil || rec.rec.accepting)
                if rec.selected?.imu == "simulated" {
                    Text("This device sends SIMULATED data. Fine for a demo, never for training.")
                        .font(Brand.body(12)).foregroundStyle(Brand.muted)
                }
            }
        }
    }

    private var labelsCard: some View {
        Card("Labels") {
            Text(rec.rec.recording
                 ? "Click (or press the key) when an activity starts; it runs until the next label or No label (0)."
                 : "Start a recording to label it. Falls: use a mat and a spotter.")
                .font(Brand.body(13)).foregroundStyle(Brand.muted)
            ForEach([RecLabel.Group.activity, .fall, .device_only], id: \.self) { g in
                BrandLabel(g == .activity ? "Activities (device worn)" : g == .fall ? "Falls (device worn)" : "Device only (not a person falling)")
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 120), spacing: 8)], spacing: 8) {
                    ForEach(RecLabel.all.filter { $0.group == g }) { l in labelButton(l) }
                }
            }
            HStack {
                Button { rec.setLabel(nil) } label: { Text("No label  0") }
                    .buttonStyle(.bordered)
                    .key("0", when: rec.rec.recording)
                Button { rec.marker("sync") } label: { Label("Sync  M", systemImage: "metronome") }
                    .buttonStyle(.bordered)
                    .key("m", when: rec.rec.recording)
            }
            .disabled(!rec.rec.recording)
            HStack {
                TextField("Note marker", text: $note)
                Button("Add") { rec.marker("note", note); note = "" }.disabled(note.isEmpty)
            }
            .disabled(!rec.rec.recording)
        }
    }

    private func labelButton(_ l: RecLabel) -> some View {
        let on = rec.rec.currentLabel == l.id
        return Button { rec.setLabel(l.id) } label: {
            HStack {
                Text(l.name).font(Brand.semibold(14)).lineLimit(1)
                Spacer(minLength: 2)
                Text(String(l.key).uppercased()).font(.system(.caption2, design: .monospaced)).opacity(0.6)
            }
            .padding(.horizontal, 10).padding(.vertical, 8)
            .frame(maxWidth: .infinity)
            .background(on ? (l.isFall ? Brand.amber : Brand.purple) : Brand.haze.opacity(0.6), in: RoundedRectangle(cornerRadius: 10))
            .foregroundStyle(on ? Brand.indigo : Brand.ink)
        }
        .buttonStyle(.plain)
        .disabled(!rec.rec.recording)
        .key(l.key, when: rec.rec.recording)
    }

    private var savedCard: some View {
        Card("Saved sessions") {
            if let url = rec.lastSaved {
                Label("Saved \(url.lastPathComponent)", systemImage: "checkmark.circle.fill").foregroundStyle(Brand.teal)
                    .font(Brand.body(14))
            }
            if rec.saved.isEmpty {
                Text("None yet. Bundles go to Documents/Lifeline Sessions, in the same format as the Research Studio (no camera).")
                    .font(Brand.body(13)).foregroundStyle(Brand.muted)
            }
            ForEach(rec.saved.prefix(8), id: \.self) { url in
                HStack {
                    Image(systemName: "folder").foregroundStyle(Brand.purple)
                    Text(url.lastPathComponent).font(Brand.body(14)).lineLimit(1).truncationMode(.middle)
                    Spacer()
                    #if targetEnvironment(macCatalyst)
                    Button("Show") { UIApplication.shared.open(url) }.buttonStyle(.borderless)
                    #else
                    ShareLink(item: url) { Image(systemName: "square.and.arrow.up") }
                    #endif
                }
            }
            #if targetEnvironment(macCatalyst)
            Button("Open the sessions folder") {
                try? FileManager.default.createDirectory(at: SessionRecorder.sessionsFolder, withIntermediateDirectories: true)
                UIApplication.shared.open(SessionRecorder.sessionsFolder)
            }
            .buttonStyle(.bordered)
            #endif
        }
    }
}

extension View {
    /// A single-key shortcut that only exists while `on` (so typing in a text field is never eaten).
    @ViewBuilder func key(_ k: Character, when on: Bool) -> some View {
        if on { keyboardShortcut(KeyEquivalent(k), modifiers: []) } else { self }
    }
}

/// White rounded card with a tracked-caps title, Steady style.
struct Card<Content: View>: View {
    let title: String
    @ViewBuilder var content: Content
    init(_ title: String, @ViewBuilder content: () -> Content) { self.title = title; self.content = content() }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            BrandLabel(title)
            content
        }
        .font(Brand.body(16))
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Brand.card, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

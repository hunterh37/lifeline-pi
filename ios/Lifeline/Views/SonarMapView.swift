import SwiftUI

struct SonarMapView: View {
    @EnvironmentObject var sonar: SonarStore
    @State private var cameraMode: SonarCameraMode = .orbit
    @State private var recenter = 0
    @State private var showHazards = false
    @State private var confirmReset = false
    @State private var blink = false

    private var hasData: Bool { !(sonar.map?.points.isEmpty ?? true) }

    var body: some View {
        ZStack {
            SonarSceneView(map: sonar.map, pose: sonar.pose, cameraMode: cameraMode, recenterToken: recenter)
                .ignoresSafeArea(edges: .top)

            if !hasData { emptyState }

            VStack(spacing: 10) {
                header
                if let w = sonar.warning { warningBanner(w).transition(.move(edge: .top).combined(with: .opacity)) }
                Spacer()
                legend
                controls
            }
            .padding(.horizontal, 12)
            .padding(.bottom, 10)
        }
        .background(Color(SonarPalette.background))
        .preferredColorScheme(.dark)
        .animation(.spring(duration: 0.35), value: sonar.warning)
        .onAppear { sonar.startPolling(); blink = true }
        .onDisappear { sonar.stopPolling() }
        .sheet(isPresented: $showHazards) { HazardListView().environmentObject(sonar).presentationDetents([.medium, .large]) }
        .confirmationDialog("Erase the map for \(sonar.deviceID)?", isPresented: $confirmReset, titleVisibility: .visible) {
            Button("Reset map", role: .destructive) { Task { await sonar.reset() } }
        } message: {
            Text("All mapped points, the walked path and hazards are deleted. The saved baseline is kept.")
        }
    }

    // MARK: Header / stats

    private var header: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Circle()
                    .fill(sonar.isLive ? Color.green : Color.gray)
                    .frame(width: 8, height: 8)
                    .shadow(color: sonar.isLive ? .green : .clear, radius: 4)
                    .opacity(sonar.isLive && blink ? 1 : 0.55)
                    .animation(sonar.isLive ? .easeInOut(duration: 0.8).repeatForever() : .default, value: blink)
                Text("EchoStep").font(.headline.weight(.bold))
                Menu {
                    let ids = Set(sonar.devices.map(\.deviceId) + [SonarStore.demoDeviceID])
                    ForEach(ids.sorted(), id: \.self) { id in
                        Button { sonar.select(id) } label: {
                            if id == sonar.deviceID { Label(id, systemImage: "checkmark") } else { Text(id) }
                        }
                    }
                } label: {
                    HStack(spacing: 3) {
                        Text(sonar.deviceID).font(.caption.monospaced())
                        Image(systemName: "chevron.down").font(.caption2)
                    }
                    .foregroundStyle(.secondary)
                }
                Spacer()
                Text(sonar.isLive ? "LIVE" : "IDLE")
                    .font(.caption2.weight(.heavy)).tracking(1.2)
                    .foregroundStyle(sonar.isLive ? .green : .secondary)
            }
            HStack(spacing: 0) {
                stat("\(sonar.stats?.points ?? sonar.map?.points.count ?? 0)", "points", "circle.grid.3x3.fill")
                stat("\(sonar.stats?.steps ?? 0)", "steps", "shoeprints.fill")
                stat(String(format: "%.1f m", sonar.stats?.distanceM ?? 0), "walked", "point.topleft.down.to.point.bottomright.curvepath")
                Button { showHazards = true } label: {
                    stat("\(sonar.stats?.hazards ?? sonar.map?.hazards.count ?? 0)", "hazards", "exclamationmark.triangle.fill",
                         tint: (sonar.map?.hazards.isEmpty ?? true) ? .secondary : Color(SonarPalette.hazard))
                }
                .buttonStyle(.plain)
            }
            if let err = sonar.lastError {
                Label(err, systemImage: "wifi.exclamationmark").font(.caption).foregroundStyle(.orange)
            }
        }
        .padding(12)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 16))
    }

    private func stat(_ value: String, _ label: String, _ symbol: String, tint: Color = .secondary) -> some View {
        VStack(spacing: 2) {
            Text(value).font(.system(.headline, design: .rounded).monospacedDigit()).contentTransition(.numericText())
            Label(label, systemImage: symbol).font(.caption2).foregroundStyle(tint).labelStyle(.titleAndIcon)
        }
        .frame(maxWidth: .infinity)
    }

    private func warningBanner(_ w: SonarWarning) -> some View {
        HStack(spacing: 10) {
            Image(systemName: "exclamationmark.triangle.fill").font(.title3)
            VStack(alignment: .leading, spacing: 1) {
                Text("Trip warning").font(.caption.weight(.heavy)).textCase(.uppercase)
                Text(w.label ?? (w.kind.map { HazardKind(rawValue: $0)?.title ?? $0 } ?? "Hazard ahead"))
                    .font(.subheadline.weight(.semibold))
            }
            Spacer()
        }
        .foregroundStyle(.black)
        .padding(12)
        .background(Color(SonarPalette.low), in: RoundedRectangle(cornerRadius: 14))
        .shadow(color: Color(SonarPalette.low).opacity(0.6), radius: 12)
    }

    // MARK: Legend / controls

    private var legend: some View {
        HStack(spacing: 12) {
            legendDot(SonarPalette.floor, "Floor")
            legendDot(SonarPalette.low, "Rug/low")
            legendDot(SonarPalette.furniture, "Furniture")
            legendDot(SonarPalette.wall, "Walls")
            legendDot(SonarPalette.hazard, "Hazard")
        }
        .font(.caption2)
        .padding(.horizontal, 10).padding(.vertical, 6)
        .background(.ultraThinMaterial, in: Capsule())
    }

    private func legendDot(_ c: UIColor, _ s: String) -> some View {
        HStack(spacing: 4) {
            Circle().fill(Color(c)).frame(width: 7, height: 7).shadow(color: Color(c), radius: 3)
            Text(s).foregroundStyle(.secondary)
        }
    }

    private var controls: some View {
        HStack(spacing: 8) {
            Picker("View", selection: $cameraMode) {
                ForEach(SonarCameraMode.allCases) { Text($0.rawValue).tag($0) }
            }
            .pickerStyle(.segmented)
            .frame(width: 110)

            iconButton("scope") { recenter += 1 }
            Spacer(minLength: 0)
            iconButton("figure.walk.motion") { Task { await sonar.demo() } }
                .accessibilityLabel("Demo walk")
            iconButton("pin.fill") { Task { await sonar.baseline() } }
                .accessibilityLabel("Save baseline")
            iconButton("trash", role: .destructive) { confirmReset = true }
                .accessibilityLabel("Reset map")
        }
        .disabled(sonar.busy)
        .padding(8)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 16))
    }

    private func iconButton(_ symbol: String, role: ButtonRole? = nil, action: @escaping () -> Void) -> some View {
        Button(role: role, action: action) {
            Image(systemName: symbol)
                .font(.system(size: 16, weight: .semibold))
                .frame(width: 40, height: 34)
        }
        .buttonStyle(.bordered)
        .tint(role == .destructive ? .red : Color(SonarPalette.floor))
    }

    // MARK: Empty state

    private var emptyState: some View {
        VStack(spacing: 14) {
            Image(systemName: "dot.radiowaves.forward")
                .font(.system(size: 44))
                .foregroundStyle(Color(SonarPalette.floor))
                .symbolEffect(.variableColor.iterative, options: .repeating)
            Text("No sonar map yet").font(.title3.weight(.semibold))
            Text("Wire the HC-SR04 to the toe of the shoe pod (TRIG → GPIO18, ECHO → GPIO19 through a 1k/2k divider, VCC 5 V) and walk around. Each step sweeps the room and the map builds here live.")
                .font(.footnote).foregroundStyle(.secondary).multilineTextAlignment(.center)
            Button {
                Task { await sonar.demo() }
            } label: {
                Label("Run demo walk", systemImage: "figure.walk.motion").padding(.horizontal, 8)
            }
            .buttonStyle(.borderedProminent)
            .tint(Color(SonarPalette.floor))
            .disabled(sonar.busy)
        }
        .padding(22)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 20))
        .padding(.horizontal, 28)
    }
}

struct HazardListView: View {
    @EnvironmentObject var sonar: SonarStore

    var body: some View {
        NavigationStack {
            List {
                let hazards = sonar.map?.hazards ?? []
                if hazards.isEmpty {
                    ContentUnavailableView("No hazards", systemImage: "checkmark.shield",
                                           description: Text("Edges, drops, clutter and new objects show up here as the map fills in."))
                }
                ForEach(hazards) { h in
                    HStack(spacing: 12) {
                        Image(systemName: h.kind.symbol)
                            .foregroundStyle(Color(h.flaggedNew ? SonarPalette.newHazard : SonarPalette.hazard))
                            .frame(width: 28)
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(h.displayLabel).font(.headline)
                                if h.flaggedNew {
                                    Text("NEW").font(.caption2.weight(.heavy))
                                        .padding(.horizontal, 5).padding(.vertical, 1)
                                        .background(Color(SonarPalette.newHazard), in: Capsule())
                                        .foregroundStyle(.black)
                                }
                            }
                            Text("\(h.kind.title) · \(String(format: "x %.2f  y %.2f m", h.x, h.y))"
                                 + (h.sizeM.map { String(format: " · %.0f cm", $0 * 100) } ?? ""))
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .navigationTitle("Hazards")
            .navigationBarTitleDisplayMode(.inline)
        }
        .preferredColorScheme(.dark)
    }
}

import SwiftUI
import UIKit

/// EchoStep brand, direction 04 "Steady" (docs/EchoStep-Brand-Styles.pdf, pages 5-7).
/// Seizure-safe rules: nothing flashes, no red alarms (urgency is steady amber plus words), low-glare surfaces.
enum Brand {
    // Palette
    static let indigo = Color(hex: 0x2B2D5C)      // Night Indigo: primary, text, wordmark
    static let purple = Color(hex: 0x7A66C7)      // Purple Day: accent, the epilepsy awareness color
    static let amber = Color(hex: 0xE8A317)       // Amber: alerts instead of red; never flashes
    static let teal = Color(hex: 0x2E8C80)        // Settle Teal: safe, resolved, lower risk
    static let haze = Color(hex: 0xF3F2F9)        // Haze: low-glare background
    // Supporting tones from the key screens
    static let muted = Color(hex: 0x6E6F8F)
    static let rule = Color(hex: 0xDCDAEB)
    static let night = Color(hex: 0x23244A)       // dimmed "during" screen
    static let nightText = Color(hex: 0xC9C7E3)

    static let uiIndigo = UIColor(hex: 0x2B2D5C)

    // Adaptive: Haze page and Night Indigo ink in light mode, the dim "during" night palette in dark mode.
    static let page = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(hex: 0x1B1C3A) : UIColor(hex: 0xF3F2F9) })
    static let card = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(hex: 0x23244A) : .white })
    static let ink = Color(UIColor { $0.userInterfaceStyle == .dark ? .white : UIColor(hex: 0x2B2D5C) })

    // Type: Gill Sans for display and body, SF Pro Rounded tracked caps for labels.
    static func display(_ size: CGFloat, relativeTo style: Font.TextStyle = .title) -> Font {
        .custom("GillSans-SemiBold", size: size, relativeTo: style)
    }
    static func body(_ size: CGFloat = 17, relativeTo style: Font.TextStyle = .body) -> Font {
        .custom("GillSans", size: size, relativeTo: style)
    }
    static func semibold(_ size: CGFloat = 17, relativeTo style: Font.TextStyle = .body) -> Font {
        .custom("GillSans-SemiBold", size: size, relativeTo: style)
    }

    /// Navigation bar titles in Gill Sans SemiBold, Night Indigo. Call once at launch.
    static func applyAppearance() {
        let nav = UINavigationBar.appearance()
        if let large = UIFont(name: "GillSans-SemiBold", size: 34) {
            nav.largeTitleTextAttributes = [.font: UIFontMetrics(forTextStyle: .largeTitle).scaledFont(for: large),
                                            .foregroundColor: UIColor { $0.userInterfaceStyle == .dark ? .white : uiIndigo }]
        }
        if let inline = UIFont(name: "GillSans-SemiBold", size: 18) {
            nav.titleTextAttributes = [.font: UIFontMetrics(forTextStyle: .headline).scaledFont(for: inline),
                                       .foregroundColor: UIColor { $0.userInterfaceStyle == .dark ? .white : uiIndigo }]
        }
    }
}

extension Color {
    init(hex: UInt32) {
        self.init(red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255)
    }
}

extension View {
    /// Low-glare Haze page behind a List or Form, white cards on top.
    func brandPage() -> some View {
        scrollContentBackground(.hidden).background(Brand.page)
    }
}

/// Small tracked-caps label ("STATUS · ACKNOWLEDGED").
struct BrandLabel: View {
    let text: String
    var color: Color = Brand.muted
    init(_ text: String, color: Color = Brand.muted) { self.text = text; self.color = color }
    var body: some View {
        Text(text.uppercased())
            .font(.system(.caption2, design: .rounded).weight(.medium))
            .tracking(1.4)
            .foregroundStyle(color)
    }
}

/// The settling wave: a damped oscillation that comes to rest, ending in a teal dot.
struct SettleWave: Shape {
    func path(in rect: CGRect) -> Path {
        let r = min(rect.width, rect.height) / 2
        let c = CGPoint(x: rect.midX, y: rect.midY)
        var p = Path()
        for i in 0...60 {
            let t = Double(i) / 60
            let y = 0.46 * exp(-3 * t) * sin(2 * .pi * 2 * t)
            let pt = CGPoint(x: c.x + (-0.64 + 1.04 * t) * r, y: c.y - y * r)
            i == 0 ? p.move(to: pt) : p.addLine(to: pt)
        }
        return p
    }
}

/// Logo mark: indigo rounded square, white settle wave, teal rest dot.
struct LifelineMark: View {
    var size: CGFloat = 32
    var reverse = false
    var body: some View {
        let r = size / 2
        ZStack {
            RoundedRectangle(cornerRadius: r * 0.5, style: .continuous)
                .fill(reverse ? Color.white : Brand.indigo)
            SettleWave()
                .stroke(reverse ? Brand.indigo : Color.white,
                        style: StrokeStyle(lineWidth: r * 0.12, lineCap: .round, lineJoin: .round))
            Circle().fill(Brand.teal)
                .frame(width: r * 0.24, height: r * 0.24)
                .offset(x: 0.58 * r)
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}

/// Mark plus "EchoStep" wordmark, used as the principal toolbar item.
struct LifelineLockup: View {
    var body: some View {
        HStack(spacing: 8) {
            LifelineMark(size: 24)
            Text("EchoStep").font(Brand.display(20, relativeTo: .headline)).tracking(0.6)
                .foregroundStyle(Brand.ink)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("EchoStep")
    }
}

/// Steady status dot: a constant glow, never a blink.
struct SteadyDot: View {
    let on: Bool
    var body: some View {
        Circle()
            .fill(on ? Brand.teal : Brand.muted.opacity(0.5))
            .frame(width: 10, height: 10)
            .shadow(color: on ? Brand.teal.opacity(0.6) : .clear, radius: 4)
    }
}

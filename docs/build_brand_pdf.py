"""Build docs/Lifeline-Brand-Styles.pdf: four brand directions for Lifeline Pi, plus seizure-safe UX research.

Run: python3 docs/build_brand_pdf.py   (needs reportlab; uses macOS system fonts)
"""
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "Lifeline-Brand-Styles.pdf"
W, H = landscape(letter)
M = 40
TOTAL = 8

# ── Fonts ──────────────────────────────────────────────────────────────
SYS, SUP = "/System/Library/Fonts/", "/System/Library/Fonts/Supplemental/"
FONTS = {
    "AvDemi": (SYS + "Avenir Next.ttc", 2), "AvMed": (SYS + "Avenir Next.ttc", 5),
    "AvReg": (SYS + "Avenir Next.ttc", 7), "AvBold": (SYS + "Avenir Next.ttc", 0),
    "AvLight": (SYS + "Avenir Next.ttc", 10),
    "Geo": (SUP + "Georgia.ttf", 0), "GeoB": (SUP + "Georgia Bold.ttf", 0),
    "GeoI": (SUP + "Georgia Italic.ttf", 0), "GeoBI": (SUP + "Georgia Bold Italic.ttf", 0),
    "Fut": (SUP + "Futura.ttc", 0), "FutB": (SUP + "Futura.ttc", 2),
    "Mono": (SYS + "Menlo.ttc", 0), "MonoB": (SYS + "Menlo.ttc", 1),
    "Gill": (SUP + "GillSans.ttc", 0), "GillSB": (SUP + "GillSans.ttc", 4), "GillB": (SUP + "GillSans.ttc", 1),
    "Rnd": (SYS + "SFNSRounded.ttf", 0),
}
for name, (path, idx) in FONTS.items():
    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=idx) if path.endswith(".ttc") else TTFont(name, path))

# ── Brand directions ───────────────────────────────────────────────────
STYLES = [
    dict(
        key="beacon", num="01", name="Beacon", mood="Clinical trust",
        concept="Calm, credible, medical-grade. Feels like something a doctor would hand you and a hospital would endorse.",
        tagline="Help, the moment you need it.",
        bg="#F4F6FA", ink="#0E2A47", muted="#5A6B80", panel="#FFFFFF", rule="#D5DCE6",
        palette=[("Harbor Navy", "#0E2A47", "Primary, wordmark, UI chrome"),
                 ("Signal Red", "#E03A3E", "SOS, alerts, the pulse"),
                 ("Clear Sky", "#3D8BFD", "Links, acknowledged state"),
                 ("Mist", "#E6ECF4", "Surfaces, cards"),
                 ("Paper", "#FFFFFF", "Background")],
        display=("AvDemi", "Avenir Next Demi Bold"), body=("AvReg", "Avenir Next Regular"),
        label=("AvMed", "Avenir Next Medium, tracked caps"),
        headline="Help is on the way.",
        voice=["Fall detected in the living room. Alerting Sarah now.",
               "Sarah is on her way. Stay where you are.",
               "All clear. Logged at 2:14 PM."],
        best="Selling to families, clinics and senior-living facilities that buy on trust and safety.",
        alert_title="Fall detected: Mom", alert_body="Living room \u00b7 just now", alert_cta="I'm on it",
    ),
    dict(
        key="hearth", num="02", name="Hearth", mood="Warm & human",
        concept="A family product, not a medical device. Soft, homey and dignified, so wearing it never feels like a label.",
        tagline="Someone's always home.",
        bg="#FBF5EC", ink="#3B2A20", muted="#86705F", panel="#FFFDF8", rule="#E9DCC8",
        palette=[("Terracotta", "#C8553D", "Primary, logo, SOS"),
                 ("Ember", "#E8A33D", "Highlights, countdown"),
                 ("Sage", "#7E9C7A", "Safe / resolved state"),
                 ("Cocoa", "#3B2A20", "Text, wordmark"),
                 ("Linen", "#FBF5EC", "Background")],
        display=("GeoBI", "Georgia Bold Italic"), body=("Geo", "Georgia Regular"),
        label=("AvDemi", "Avenir Next Demi Bold, small caps feel"),
        headline="We've got you, Mom.",
        voice=["Looks like Mom took a tumble. Want to call her?",
               "You're on it. We told her help is coming.",
               "Everyone's okay. Nice work, team."],
        best="Direct-to-family sales and gifting; the adult child buying for a parent who hates \"alarm\" products.",
        alert_title="Mom may have fallen", alert_body="Kitchen \u00b7 a moment ago", alert_cta="I'll check on her",
    ),
    dict(
        key="signal", num="03", name="Signal", mood="Bold open-source tech",
        concept="Loud, fast, unapologetically hardware. Leans into the Raspberry Pi, open-source, under-$100 story.",
        tagline="10 seconds to help. $0 a month.",
        bg="#0B0C0E", ink="#F2F2F0", muted="#8A8F98", panel="#16181C", rule="#2A2D33",
        palette=[("Void", "#0B0C0E", "Background"),
                 ("Volt", "#C6FF3D", "Primary, logo, live state"),
                 ("Alarm", "#FF4D2E", "SOS, alerts"),
                 ("Graphite", "#2A2D33", "Panels, lines"),
                 ("Bone", "#F2F2F0", "Text")],
        display=("FutB", "Futura Bold"), body=("Mono", "Menlo Regular"),
        label=("MonoB", "Menlo Bold, all caps"),
        headline="SOS. PHONE. 10s.",
        voice=["ALERT 0042 \u00b7 FALL \u00b7 IMPACT 3.1g \u00b7 LIVING ROOM",
               "ACK by sarah \u00b7 pendant chime sent",
               "RESOLVED \u00b7 t+04:12 \u00b7 note saved"],
        best="Hackathon judges, makers, open-source community and tech-savvy caregivers who self-host.",
        alert_title="FALL \u00b7 pendant-01", alert_body="impact 3.1g \u00b7 t+00:08", alert_cta="ACK",
    ),
    dict(
        key="steady", num="04", name="Steady", mood="Seizure-safe calm",
        concept="Built for people living with epilepsy and the people who watch over them. Nothing flashes, nothing "
                "shouts, and every screen still works for someone who has just had a seizure.",
        tagline="Calm before, during and after.",
        bg="#F3F2F9", ink="#2B2D5C", muted="#6E6F8F", panel="#FFFFFF", rule="#DCDAEB",
        palette=[("Night Indigo", "#2B2D5C", "Primary, text, wordmark"),
                 ("Purple Day", "#7A66C7", "Accent; the epilepsy awareness color"),
                 ("Amber", "#E8A317", "Alerts instead of red; never flashes"),
                 ("Settle Teal", "#2E8C80", "Safe, resolved, lower risk"),
                 ("Haze", "#F3F2F9", "Low-glare background")],
        display=("GillSB", "Gill Sans SemiBold"), body=("Gill", "Gill Sans Regular"),
        label=("Rnd", "SF Pro Rounded, tracked caps"),
        headline="You're safe. Anna knows.",
        voice=["Possible seizure, 1 min 42 s so far. Anna and Raj are on their way.",
               "Lower risk today. You slept well and took every dose.",
               "It's over. Take your time. We saved it to your diary."],
        best="Epilepsy care: wearers, family caregivers and neurology clinics. Its calm, flash-free defaults also suit every other user.",
        alert_title="Possible seizure: Mom", alert_body="Timer 01:42 \u00b7 bedroom \u00b7 lying down", alert_cta="I'm with her",
    ),
]
for s in STYLES:
    for k in ("bg", "ink", "muted", "panel", "rule"):
        s[k] = HexColor(s[k])
    s["c"] = [HexColor(hx) for _, hx, _ in s["palette"]]


# ── Drawing helpers ────────────────────────────────────────────────────
def text(c, x, y, s, font, size, color, anchor="l", space=0):
    c.setFillColor(color)
    if space:
        c.saveState()
        t = c.beginText()
        t.setFont(font, size)
        t.setCharSpace(space)
        w = pdfmetrics.stringWidth(s, font, size) + space * (len(s) - 1)
        x = x - w / 2 if anchor == "c" else x - w if anchor == "r" else x
        t.setTextOrigin(x, y)
        t.textOut(s)
        c.drawText(t)
        c.restoreState()
        return
    c.setFont(font, size)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[anchor](x, y, s)


def para(c, x, y, s, font, size, color, width, leading=None):
    leading = leading or size * 1.4
    for line in simpleSplit(s, font, size, width):
        text(c, x, y, line, font, size, color)
        y -= leading
    return y


def lum(col):
    return 0.299 * col.red + 0.587 * col.green + 0.114 * col.blue


def heart(c, cx, cy, s, color):
    p = c.beginPath()
    p.moveTo(cx, cy - 0.5 * s)
    p.curveTo(cx - 0.2 * s, cy - 0.3 * s, cx - 0.6 * s, cy - 0.05 * s, cx - 0.6 * s, cy + 0.2 * s)
    p.curveTo(cx - 0.6 * s, cy + 0.55 * s, cx - 0.12 * s, cy + 0.62 * s, cx, cy + 0.3 * s)
    p.curveTo(cx + 0.12 * s, cy + 0.62 * s, cx + 0.6 * s, cy + 0.55 * s, cx + 0.6 * s, cy + 0.2 * s)
    p.curveTo(cx + 0.6 * s, cy - 0.05 * s, cx + 0.2 * s, cy - 0.3 * s, cx, cy - 0.5 * s)
    p.close()
    c.setFillColor(color)
    c.drawPath(p, stroke=0, fill=1)


def mark(c, st, cx, cy, r, reverse=False):
    """Draw the style's logo mark centred at (cx, cy) with radius r."""
    k, col = st["key"], st["c"]
    if k == "beacon":
        c.setFillColor(white if reverse else col[0])
        c.circle(cx, cy, r, stroke=0, fill=1)
        pts = [(-0.72, 0), (-0.32, 0), (-0.2, 0.18), (-0.06, -0.42), (0.1, 0.52), (0.24, -0.12), (0.34, 0), (0.58, 0)]
        c.setStrokeColor(col[0] if reverse else white)
        c.setLineWidth(r * 0.11)
        c.setLineCap(1)
        c.setLineJoin(1)
        p = c.beginPath()
        p.moveTo(cx + pts[0][0] * r, cy + pts[0][1] * r)
        for px, py in pts[1:]:
            p.lineTo(cx + px * r, cy + py * r)
        c.drawPath(p, stroke=1, fill=0)
        c.setFillColor(col[1])
        c.circle(cx + 0.68 * r, cy, r * 0.11, stroke=0, fill=1)
    elif k == "hearth":
        bg = white if reverse else col[0]
        fg = col[0] if reverse else HexColor("#FBF5EC")
        c.setFillColor(bg)
        c.roundRect(cx - r, cy - r, 2 * r, 2 * r, r * 0.42, stroke=0, fill=1)
        # roof
        c.setStrokeColor(fg)
        c.setLineWidth(r * 0.12)
        c.setLineCap(1)
        c.setLineJoin(1)
        p = c.beginPath()
        p.moveTo(cx - 0.62 * r, cy + 0.05 * r)
        p.lineTo(cx, cy + 0.6 * r)
        p.lineTo(cx + 0.62 * r, cy + 0.05 * r)
        c.drawPath(p, stroke=1, fill=0)
        heart(c, cx, cy - 0.12 * r, r * 0.78, fg)
        c.setFillColor(col[1])
        c.circle(cx + 0.42 * r, cy + 0.52 * r, r * 0.09, stroke=0, fill=1)
    elif k == "steady":
        c.setFillColor(white if reverse else col[0])
        c.roundRect(cx - r, cy - r, 2 * r, 2 * r, r * 0.5, stroke=0, fill=1)
        import math
        c.setStrokeColor(col[0] if reverse else white)
        c.setLineWidth(r * 0.12)
        c.setLineCap(1)
        c.setLineJoin(1)
        p = c.beginPath()
        x0, x1 = -0.64, 0.4
        for i in range(61):
            t = i / 60
            yv = 0.46 * math.exp(-3.0 * t) * math.sin(2 * math.pi * 2.0 * t)
            px, py = cx + (x0 + (x1 - x0) * t) * r, cy + yv * r
            p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
        c.drawPath(p, stroke=1, fill=0)
        c.setFillColor(col[3])
        c.circle(cx + 0.58 * r, cy, r * 0.12, stroke=0, fill=1)
    else:  # signal
        if not reverse:
            c.setFillColor(col[0])
            c.rect(cx - r, cy - r, 2 * r, 2 * r, stroke=0, fill=1)
        ox, oy = cx - 0.55 * r, cy - 0.55 * r
        c.setFillColor(col[1])
        c.circle(ox, oy, r * 0.17, stroke=0, fill=1)
        c.setStrokeColor(col[1])
        c.setLineWidth(r * 0.13)
        c.setLineCap(0)
        for i, rad in enumerate((0.55, 0.9, 1.25)):
            rr = rad * r
            if i == 2:
                c.setStrokeColor(col[2])
            c.arc(ox - rr, oy - rr, ox + rr, oy + rr, 5, 80)


def wordmark(c, st, cx, y, size, color=None):
    k = st["key"]
    color = color or (st["c"][0] if k == "beacon" else st["c"][3] if k == "hearth" else st["ink"])
    if k == "beacon":
        text(c, cx, y, "LIFELINE", "AvDemi", size, color, "c", space=size * 0.28)
    elif k == "hearth":
        text(c, cx, y, "lifeline", "GeoBI", size * 1.25, color, "c")
    elif k == "steady":
        text(c, cx, y, "Lifeline", "GillSB", size * 1.3, st["c"][0], "c", space=size * 0.06)
    else:
        w1 = pdfmetrics.stringWidth("LIFELINE", "FutB", size)
        w2 = pdfmetrics.stringWidth("//PI", "MonoB", size * 0.8)
        x = cx - (w1 + w2 + 3) / 2
        text(c, x, y, "LIFELINE", "FutB", size, color)
        text(c, x + w1 + 3, y, "//PI", "MonoB", size * 0.8, st["c"][1])


def label(c, st, x, y, s):
    f = st["label"][0]
    text(c, x, y, s.upper(), f, 7, st["muted"], space=1.3)


def phone(c, st, x, y, w, h):
    col, k = st["c"], st["key"]
    dark = k == "signal"
    frame = HexColor("#000000") if not dark else HexColor("#2A2D33")
    c.setFillColor(frame)
    c.roundRect(x, y, w, h, 22, stroke=0, fill=1)
    screen = {"beacon": HexColor("#1D2733"), "hearth": HexColor("#E9DCC8"), "signal": HexColor("#0B0C0E"),
              "steady": HexColor("#E4E2F1")}[k]
    c.setFillColor(screen)
    c.roundRect(x + 6, y + 6, w - 12, h - 12, 17, stroke=0, fill=1)
    c.setFillColor(frame)
    c.roundRect(x + w / 2 - 22, y + h - 20, 44, 9, 4.5, stroke=0, fill=1)
    lock = st["ink"] if k in ("hearth", "steady") else white
    text(c, x + w / 2, y + h - 52, "9:41", st["display"][0], 26, lock, "c")
    text(c, x + w / 2, y + h - 66, "Tuesday, December 22", st["body"][0], 6.5, lock, "c")
    # notification card
    cx0, cw, ch = x + 12, w - 24, 78
    cy0 = y + h - 82 - ch
    card = {"beacon": HexColor("#FFFFFF"), "hearth": HexColor("#FFFDF8"), "signal": HexColor("#16181C"),
            "steady": HexColor("#FFFFFF")}[k]
    c.setFillColor(card)
    c.roundRect(cx0, cy0, cw, ch, 12 if k != "signal" else 3, stroke=0, fill=1)
    if k == "signal":
        c.setFillColor(col[2])
        c.rect(cx0, cy0, 3, ch, stroke=0, fill=1)
    if k == "steady":
        c.setFillColor(col[2])
        c.roundRect(cx0 + cw - 40, cy0 + ch - 22, 33, 11, 5.5, stroke=0, fill=1)
        text(c, cx0 + cw - 23.5, cy0 + ch - 18.8, "01:42", "Rnd", 6.3, col[0], "c")
    mark(c, st, cx0 + 15, cy0 + ch - 15, 7)
    nm = "LIFELINE" if k != "hearth" else "lifeline"
    text(c, cx0 + 27, cy0 + ch - 18, nm, st["label"][0], 6, st["muted"], space=0.6)
    if k != "steady":
        text(c, cx0 + cw - 8, cy0 + ch - 18, "now", st["body"][0], 6, st["muted"], "r")
    tcol = {"beacon": col[1], "hearth": col[0], "signal": col[2], "steady": col[0]}[k]
    text(c, cx0 + 9, cy0 + ch - 36, st["alert_title"], st["display"][0], 9.5, tcol)
    text(c, cx0 + 9, cy0 + ch - 48, st["alert_body"], st["body"][0], 7, st["ink"] if k != "beacon" else col[0])
    bcol = col[0] if k == "beacon" else col[0] if k == "hearth" else col[1]
    btxt = white if k != "signal" else col[0]
    c.setFillColor(bcol)
    c.roundRect(cx0 + 9, cy0 + 8, cw - 18, 16, 8 if k != "signal" else 1, stroke=0, fill=1)
    text(c, cx0 + cw / 2, cy0 + 13, st["alert_cta"], st["label"][0], 7.5, btxt, "c")
    # second, quieter card
    cy1 = cy0 - 40
    c.setFillColor(card)
    c.roundRect(cx0, cy1, cw, 32, 10 if k != "signal" else 3, stroke=0, fill=1)
    ok = col[3] if k == "beacon" else col[2] if k == "hearth" else col[1]
    ok = col[2] if k in ("beacon", "steady") else ok
    c.setFillColor(ok)
    c.circle(cx0 + 12, cy1 + 16, 3.5, stroke=0, fill=1)
    msg = {"beacon": "Pendant online \u00b7 battery 82%", "hearth": "Mom's pendant is happy \u00b7 82%",
           "signal": "hb ok \u00b7 batt 82% \u00b7 rssi -61", "steady": "Call 911 at 5:00 if it hasn't stopped"}[k]
    text(c, cx0 + 21, cy1 + 13.5, msg, st["body"][0], 6.4, st["ink"] if k != "beacon" else col[0])
    c.setFillColor(st["ink"] if k in ("hearth", "steady") else white)
    c.roundRect(x + w / 2 - 24, y + 12, 48, 3, 1.5, stroke=0, fill=1)


def pendant(c, st, cx, cy, r):
    col, k = st["c"], st["key"]
    body = {"beacon": HexColor("#FFFFFF"), "hearth": HexColor("#E9DCC8"), "signal": HexColor("#2A2D33"),
            "steady": HexColor("#FFFFFF")}[k]
    rim = {"beacon": col[0], "hearth": col[0], "signal": col[1], "steady": col[0]}[k]
    # cord
    c.setStrokeColor(st["muted"])
    c.setLineWidth(1.2)
    c.line(cx - r * 0.9, cy + r * 2.0, cx, cy + r * 1.12)
    c.line(cx + r * 0.9, cy + r * 2.0, cx, cy + r * 1.12)
    c.setFillColor(rim)
    c.circle(cx, cy + r * 1.08, r * 0.1, stroke=0, fill=1)
    if k == "signal":
        c.setFillColor(body)
        c.roundRect(cx - r, cy - r, 2 * r, 2 * r, r * 0.2, stroke=0, fill=1)
        c.setStrokeColor(rim)
        c.setLineWidth(1.5)
        c.roundRect(cx - r, cy - r, 2 * r, 2 * r, r * 0.2, stroke=1, fill=0)
    else:
        c.setFillColor(rim)
        c.circle(cx, cy, r, stroke=0, fill=1)
        c.setFillColor(body)
        c.circle(cx, cy, r * 0.9, stroke=0, fill=1)
    btn = {"beacon": col[1], "hearth": col[0], "signal": col[2], "steady": col[2]}[k]
    c.setFillColor(btn)
    c.circle(cx, cy - r * 0.05, r * 0.52, stroke=0, fill=1)
    sos_font = "GeoB" if k == "hearth" else "GillB" if k == "steady" else st["label"][0]
    text(c, cx, cy - r * 0.05 - r * 0.13, "help" if k == "hearth" else "SOS", sos_font, r * 0.36,
         col[0] if k == "steady" else white, "c")
    led = {"beacon": col[2], "hearth": col[2], "signal": col[1], "steady": col[3]}[k]
    if k == "steady":  # steady glow halo instead of a blinking LED
        c.setFillColor(HexColor("#BFE3DE"))
        c.circle(cx, cy + r * 0.7, r * 0.15, stroke=0, fill=1)
    c.setFillColor(led)
    c.circle(cx, cy + r * 0.7, r * 0.07, stroke=0, fill=1)


def footer(c, st, page):
    col = st["muted"] if st else HexColor("#8A8F98")
    text(c, M, 22, "LIFELINE PI \u00b7 BRAND DIRECTIONS \u00b7 DECEMBER 2026", "AvMed", 6.5, col, space=1.2)
    text(c, W - M, 22, f"{page} / {TOTAL}", "AvMed", 6.5, col, "r")


# ── Pages ──────────────────────────────────────────────────────────────
def cover(c):
    c.setFillColor(HexColor("#F7F6F3"))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    ink, muted = HexColor("#16181C"), HexColor("#6B6F78")
    text(c, M, H - 70, "LIFELINE PI", "AvMed", 9, muted, space=2.4)
    text(c, M, H - 120, "Four brand directions", "AvDemi", 40, ink)
    para(c, M, H - 148,
         "One product, four distinct personalities. Each direction is a complete starting kit: logo mark, "
         "wordmark, palette, type, a caregiver alert on the phone, the pendant itself, and how the brand talks. "
         "Direction 04 is new and follows seizure-safe UX research (pages 6 and 7).",
         "AvReg", 11.5, muted, 520, 17)
    gap, th = 16, 250
    tw = (W - 2 * M - 3 * gap) / 4
    for i, st in enumerate(STYLES):
        x, y = M + i * (tw + gap), 92
        c.setFillColor(st["bg"])
        c.roundRect(x, y, tw, th, 14, stroke=0, fill=1)
        if st["key"] != "signal":
            c.setStrokeColor(st["rule"])
            c.setLineWidth(0.8)
            c.roundRect(x, y, tw, th, 14, stroke=1, fill=0)
        mark(c, st, x + tw / 2, y + th - 80, 36)
        wordmark(c, st, x + tw / 2, y + th - 146, 14)
        text(c, x + 18, y + 56, st["num"], "AvMed", 8, st["muted"], space=1.5)
        text(c, x + 18, y + 36, st["name"], st["display"][0], 20, st["ink"])
        text(c, x + 18, y + 20, st["mood"], st["body"][0], 9, st["muted"])
        for j, sw in enumerate(st["c"]):
            c.setFillColor(sw)
            c.circle(x + tw - 16 - j * 12, y + 58, 4.5, stroke=0, fill=1)
            c.setStrokeColor(st["rule"])
            c.setLineWidth(0.5)
            c.circle(x + tw - 16 - j * 12, y + 58, 4.5, stroke=1, fill=0)
    footer(c, None, 1)


def style_page(c, st, page):
    col = st["c"]
    c.setFillColor(st["bg"])
    c.rect(0, 0, W, H, stroke=0, fill=1)

    # header
    text(c, M, H - 50, f"DIRECTION {st['num']}  \u00b7  {st['mood'].upper()}", st["label"][0], 8, st["muted"], space=1.6)
    text(c, M, H - 92, st["name"], st["display"][0], 40, st["ink"])
    para(c, M, H - 112, st["concept"], st["body"][0], 9.5, st["muted"], 420, 13.5)
    tag_col = col[1] if st["key"] != "hearth" else col[0]
    if st["key"] in ("signal", "steady"):
        tag_col = col[1]
    text(c, W - M, H - 92, f"\u201c{st['tagline']}\u201d", st["display"][0], 15, tag_col, "r")
    text(c, W - M, H - 108, "TAGLINE", st["label"][0], 6.5, st["muted"], "r", space=1.3)
    c.setStrokeColor(st["rule"])
    c.setLineWidth(0.8)
    c.line(M, H - 146, W - M, H - 146)

    top = H - 162  # top of content row 1
    # logo panel
    lx, lw, lh = M, 250, 200
    ly = top - lh
    c.setFillColor(st["panel"])
    c.roundRect(lx, ly, lw, lh, 12, stroke=0, fill=1)
    label(c, st, lx + 14, top - 18, "Logo")
    mark(c, st, lx + lw / 2, ly + 115, 42)
    wordmark(c, st, lx + lw / 2, ly + 46, 17)
    # small reverse / icon sizes
    rev_bg = col[0] if st["key"] != "signal" else col[1]
    c.setFillColor(rev_bg)
    c.roundRect(lx + lw - 44, ly + 10, 32, 32, 8, stroke=0, fill=1)
    if st["key"] == "signal":
        c.setFillColor(col[1])
        c.roundRect(lx + lw - 44, ly + 10, 32, 32, 8, stroke=0, fill=1)
        mark(c, dict(st, c=[col[1], col[0], col[0], col[3], col[4]]), lx + lw - 28, ly + 26, 11, reverse=True)
    else:
        mark(c, st, lx + lw - 28, ly + 26, 11, reverse=True)
    mark(c, st, lx + lw - 64, ly + 26, 8)
    text(c, lx + 14, ly + 22, "Mark \u00b7 small \u00b7 reverse", st["body"][0], 6.5, st["muted"])

    # palette
    px, pw = M + 270, 250
    label(c, st, px, top - 10, "Color")
    sh, sg = 34, 5
    for i, (nm, hx, role) in enumerate(st["palette"]):
        y = top - 22 - (i + 1) * sh - i * sg
        c.setFillColor(col[i])
        c.roundRect(px, y, 120, sh, 6, stroke=0, fill=1)
        if lum(col[i]) > 0.92 or (st["key"] == "signal" and i == 0):
            c.setStrokeColor(st["rule"])
            c.setLineWidth(0.8)
            c.roundRect(px, y, 120, sh, 6, stroke=1, fill=0)
        tc = HexColor("#111111") if lum(col[i]) > 0.6 else white
        text(c, px + 9, y + 19, nm, st["label"][0], 8, tc)
        text(c, px + 9, y + 8, hx.upper(), st["body"][0] if st["key"] == "signal" else "Mono", 6.8, tc)
        para(c, px + 130, y + 19, role, st["body"][0], 7.4, st["ink"], 120, 9.5)

    # phone
    phone(c, st, W - M - 172, top - 250, 172, 262)

    # typography
    ty = top - 238
    label(c, st, M, ty, "Type")
    text(c, M, ty - 36, st["headline"], st["display"][0], 27, st["ink"])
    text(c, M, ty - 54, f"Display \u2014 {st['display'][1]}", st["body"][0], 7.5, st["muted"])
    y = para(c, M, ty - 76,
             "Body copy sits here. When the pendant detects a fall, the wearer gets a 15-second countdown to cancel, "
             "then every caregiver is notified with what happened and where.",
             st["body"][0], 9.2, st["ink"], 320, 13)
    text(c, M, y - 2, f"Body \u2014 {st['body'][1]}", st["body"][0], 7.5, st["muted"])
    text(c, M, y - 24, "STATUS \u00b7 ACKNOWLEDGED \u00b7 RESOLVED", st["label"][0], 8, col[1] if st["key"] != "hearth" else col[0], space=1.4)
    text(c, M, y - 37, f"Label \u2014 {st['label'][1]}", st["body"][0], 7.5, st["muted"])

    # pendant + best for
    pxx = M + 380
    label(c, st, pxx, ty, "Pendant")
    pendant(c, st, pxx + 45, ty - 82, 28)
    label(c, st, pxx, ty - 128, "Best for")
    para(c, pxx, ty - 142, st["best"], st["body"][0], 8, st["ink"], 170, 11)

    # voice (under the phone)
    vx, vw = W - M - 172, 172
    vy = top - 266
    label(c, st, vx, vy, "Voice")
    y = vy - 16
    bar = col[1] if st["key"] != "hearth" else col[0]
    for line in st["voice"]:
        n = len(simpleSplit(line, st["body"][0], 8, vw - 10))
        c.setFillColor(bar)
        c.rect(vx, y - 2.5 - 10 * (n - 1), 2, 10.5 + 10 * (n - 1), stroke=0, fill=1)
        y = para(c, vx + 8, y, line, st["body"][0], 8, st["ink"], vw - 10, 10) - 7

    footer(c, st, page)


def compare(c):
    bg, ink, muted, rule = HexColor("#F7F6F3"), HexColor("#16181C"), HexColor("#6B6F78"), HexColor("#DEDCD6")
    c.setFillColor(bg)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    text(c, M, H - 50, "SIDE BY SIDE", "AvMed", 8, muted, space=1.6)
    text(c, M, H - 92, "How the four compare", "AvDemi", 30, ink)
    rows = [
        ("Feels like", ["A trusted medical service", "A family member checking in", "A hacker's open hardware project",
                        "A calm companion for life with epilepsy"]),
        ("Primary buyer", ["Families, clinics, senior living", "Adult children buying for a parent",
                           "Judges, makers, self-hosters", "People with epilepsy, caregivers, neuro clinics"]),
        ("Logo idea", ["Heartbeat line inside a beacon", "A heart under a roof", "Radio waves from a single point",
                       "A wave that settles into calm"]),
        ("Type", ["Avenir Next, geometric sans", "Georgia, warm serif", "Futura + Menlo mono",
                  "Gill Sans + SF Pro Rounded"]),
        ("SOS color", ["Signal Red #E03A3E", "Terracotta #C8553D", "Alarm #FF4D2E on black",
                       "Amber #E8A317; never red, never flashing"]),
        ("Seizure-safe?", ["Partly: red alerts would need to be steady", "Partly: warm reds, low glare",
                           "No: dark, high-contrast, red on black", "Yes, by design (pages 6 and 7)"]),
        ("Strength", ["Instant credibility; easy sell to institutions",
                      "Removes the stigma of wearing an alarm",
                      "Memorable on a demo stage; tells the $0/month story",
                      "Safe for photosensitive users; built for the minutes after a seizure"]),
        ("Watch out for", ["Can feel cold or generic next to incumbents",
                           "Risks looking less serious in an emergency",
                           "Dark UI is harder for older eyes; niche appeal",
                           "Narrower story; needs real seizure detection, not just falls"]),
    ]
    x0, lw = M, 112
    colw = (W - 2 * M - lw - 18) / 4
    y = H - 140
    for i, st in enumerate(STYLES):
        x = x0 + lw + i * (colw + 6)
        c.setFillColor(st["bg"])
        c.roundRect(x, y - 30, colw, 46, 8, stroke=0, fill=1)
        mark(c, st, x + 22, y - 7, 13)
        text(c, x + 42, y - 4, st["name"], st["display"][0], 14, st["ink"])
        text(c, x + 42, y - 17, st["mood"], st["body"][0], 6.8, st["muted"])
    y -= 52
    for name, vals in rows:
        hgt = max(len(simpleSplit(v, "AvReg", 8.5, colw - 14)) for v in vals) * 11.5 + 14
        c.setStrokeColor(rule)
        c.setLineWidth(0.6)
        c.line(x0, y + 4, W - M, y + 4)
        text(c, x0, y - 10, name.upper(), "AvMed", 7.5, muted, space=1.2)
        for i, v in enumerate(vals):
            para(c, x0 + lw + i * (colw + 6) + 7, y - 10, v, "AvReg", 8.5, ink, colw - 14, 11.5)
        y -= hgt
    c.setFillColor(HexColor("#FFFFFF"))
    c.roundRect(M, 44, W - 2 * M, 56, 8, stroke=0, fill=1)
    text(c, M + 16, 82, "SUGGESTED USE", "AvMed", 7, muted, space=1.3)
    para(c, M + 16, 67,
         "Signal wins the hackathon stage. If Lifeline Pi is for people with epilepsy, Steady is the only direction "
         "that is safe by default; its patterns (no flashing, no red alarms, a seizure timer) are worth keeping whichever look wins.",
         "AvReg", 9, ink, W - 2 * M - 32, 12)
    footer(c, None, TOTAL)


# ── Seizure-safe research pages (direction 04) ─────────────────────────
STEADY = STYLES[3]
SC = STEADY["c"]

PATTERNS = [
    ("Before", "a seizure, when forecasting", [
        ("Risk in words, with a reason",
         "Show Lower, Elevated or High plus the why: \"short sleep, missed dose\". Studies have not settled the best "
         "format, so start with words and test; bare percentages invite false precision."),
        ("Say how sure we are",
         "Forecasts are often wrong: in one study only 40% of users found theirs accurate enough to use. Always show "
         "confidence, and let people hide the forecast."),
        ("Give a sense of control",
         "The most common reaction to a forecast was feeling more in control. Pair every risk level with one small "
         "action: take meds on time, don't swim alone, tell someone."),
    ]),
    ("During", "a seizure, for the caregiver", [
        ("Timer first",
         "The alert opens on a live seizure timer and three first-aid steps. At 5 minutes it prompts a 911 call, "
         "the standard first-aid threshold."),
        ("Assume the wearer can't respond",
         "Nobody presses cancel mid-seizure. A countdown is fine, but the alert must go out by default and need a "
         "deliberate press to stop."),
        ("Escalate until someone answers",
         "EpiMonitor calls and texts caregivers, who need no app, and calls again if nobody picks up. Roll on to "
         "the next person until someone acknowledges."),
        ("Never fail silently",
         "EpiMonitor sends no alert without internet. If a pendant goes quiet, tell the caregivers it is offline "
         "rather than letting them think all is well."),
    ]),
    ("After", "a seizure, for the wearer", [
        ("Design for the confused minutes",
         "People are often confused and exhausted afterwards. One short message, very large type, one big button: "
         "\"I'm okay\"."),
        ("Log now, ask later",
         "Save time, length, place and motion to the diary automatically. Ask about seizure type and triggers later, "
         "once the person is clear-headed."),
    ]),
    ("Always", "sensory safety", [
        ("Nothing flashes",
         "WCAG 2.3.1 allows at most 3 flashes a second; aim for none. Use slow fades and a steady glow on screens "
         "and the pendant LED alike."),
        ("No red alarms",
         "Saturated red flashing is the most likely to trigger a seizure, so WCAG tests it separately. Signal "
         "urgency with steady amber and words."),
        ("Low glare, no stripes",
         "Avoid bold stripes, checkerboards and bright white screens. Offer a dim mode for the hours after a seizure."),
    ]),
]


def research_page(c, page):
    st = STEADY
    c.setFillColor(st["bg"])
    c.rect(0, 0, W, H, stroke=0, fill=1)
    text(c, M, H - 50, "DIRECTION 04  \u00b7  RESEARCH", "Rnd", 8, st["muted"], space=1.6)
    text(c, M, H - 88, "Seizure-safe UX patterns", "GillSB", 34, st["ink"])
    para(c, M, H - 108,
         "Benchmarked against Empatica's EpiMonitor (EmbracePlus watch plus phone app), published research on "
         "seizure-forecasting apps, and the WCAG flash rules. These patterns apply to whichever look you pick.",
         "Gill", 10.5, st["muted"], 560, 14)

    # EpiMonitor strip
    sy, sh = H - 222, 84
    c.setFillColor(st["panel"])
    c.roundRect(M, sy, W - 2 * M, sh, 10, stroke=0, fill=1)
    label(c, st, M + 14, sy + sh - 16, "How EpiMonitor handles a seizure")
    steps = ["Watch senses motion and skin activity (EDA)", "Countdown; the wearer can cancel",
             "Phone call + SMS to caregivers; no app needed", "Calls again if nobody answers",
             "Saved to a diary beside sleep and activity"]
    sw = (W - 2 * M - 28 - 190) / 5
    for i, t in enumerate(steps):
        x = M + 14 + i * sw
        c.setFillColor(SC[1])
        c.circle(x + 7, sy + 44, 7, stroke=0, fill=1)
        text(c, x + 7, sy + 41.5, str(i + 1), "GillSB", 8, white, "c")
        para(c, x + 19, sy + 47, t, "Gill", 8.4, st["ink"], sw - 26, 10)
    gx = W - M - 190
    c.setStrokeColor(st["rule"])
    c.setLineWidth(0.8)
    c.line(gx - 8, sy + 10, gx - 8, sy + sh - 10)
    text(c, gx, sy + sh - 16, "GAPS THEY LIST", "Rnd", 7, SC[2], space=1.3)
    para(c, gx, sy + 50,
         "No alert without internet. False alarms during vigorous activity. Convulsive seizures only. "
         "Manual alerts only on the paid Plus plan.", "Gill", 8.4, st["ink"], 180, 10.5)

    # pattern grid: 4 columns by moment
    gy = sy - 22
    cw = (W - 2 * M - 3 * 16) / 4
    for i, (moment, sub, items) in enumerate(PATTERNS):
        x = M + i * (cw + 16)
        col = SC[2] if moment == "During" else SC[3] if moment == "After" else SC[1]
        c.setFillColor(col)
        c.rect(x, gy - 2, cw, 2.5, stroke=0, fill=1)
        text(c, x, gy - 18, moment, "GillSB", 15, st["ink"])
        text(c, x + pdfmetrics.stringWidth(moment, "GillSB", 15) + 6, gy - 18, sub, "Gill", 8.5, st["muted"])
        y = gy - 38
        for title, body in items:
            text(c, x, y, title, "GillSB", 10.4, st["ink"])
            y = para(c, x, y - 13.5, body, "Gill", 9.2, st["ink"], cw, 11.8) - 11

    para(c, M, 42,
         "Sources: empatica.com/epimonitor/how-it-works and EpiMonitor support pages (vendor claims) \u00b7 Stirling et al. 2024, "
         "User experience of a seizure risk forecasting app, Epilepsy & Behavior Open \u00b7 Grzeskowiak & Dumanis 2021, "
         "Seizure forecasting: patient and caregiver perspectives \u00b7 W3C WCAG 2.2, SC 2.3.1 \u00b7 Epilepsy Foundation seizure first aid.",
         "Gill", 6.8, st["muted"], W - 2 * M, 8.5)
    footer(c, st, page)


def frame(c, x, y, w, h, screen):
    c.setFillColor(HexColor("#000000"))
    c.roundRect(x, y, w, h, 20, stroke=0, fill=1)
    c.setFillColor(screen)
    c.roundRect(x + 5, y + 5, w - 10, h - 10, 16, stroke=0, fill=1)
    c.setFillColor(HexColor("#000000"))
    c.roundRect(x + w / 2 - 20, y + h - 18, 40, 8, 4, stroke=0, fill=1)


def screen_forecast(c, x, y, w, h):
    st = STEADY
    frame(c, x, y, w, h, HexColor("#F3F2F9"))
    ix, iw = x + 16, w - 32
    t = y + h - 44
    text(c, ix, t, "TODAY", "Rnd", 7, st["muted"], space=1.2)
    text(c, ix, t - 26, "Lower risk", "GillSB", 22, SC[3])
    # 3-step scale, steady fills
    segw = (iw - 8) / 3
    for i, (nm, col) in enumerate([("Lower", SC[3]), ("Elevated", SC[2]), ("High", SC[1])]):
        sx = ix + i * (segw + 4)
        c.setFillColor(col if i == 0 else HexColor("#DCDAEB"))
        c.roundRect(sx, t - 48, segw, 8, 4, stroke=0, fill=1)
        text(c, sx + segw / 2, t - 59, nm, "Gill", 6.5, st["ink"] if i == 0 else st["muted"], "c")
    text(c, ix, t - 80, "How sure: medium", "GillSB", 8.5, st["ink"])
    para(c, ix, t - 93, "Because you slept 7 h and took every dose.", "Gill", 8, st["muted"], iw, 10)
    # card
    cy = t - 172
    c.setFillColor(white)
    c.roundRect(ix - 4, cy, iw + 8, 52, 10, stroke=0, fill=1)
    c.setFillColor(SC[2])
    c.circle(ix + 6, cy + 38, 3.5, stroke=0, fill=1)
    text(c, ix + 14, cy + 35.5, "Tonight: elevated", "GillSB", 8.5, st["ink"])
    para(c, ix + 2, cy + 22, "Short sleep last night. Try to be in bed by 10.", "Gill", 7.6, st["muted"], iw - 2, 9.5)
    # actions
    c.setFillColor(SC[0])
    c.roundRect(ix, y + 44, iw, 24, 12, stroke=0, fill=1)
    text(c, ix + iw / 2, y + 52.5, "Remind me about my dose", "GillSB", 8, white, "c")
    text(c, ix + iw / 2, y + 26, "Hide forecasts", "Gill", 7.5, st["muted"], "c")


def screen_during(c, x, y, w, h):
    st = STEADY
    frame(c, x, y, w, h, HexColor("#23244A"))
    ix, iw = x + 16, w - 32
    t = y + h - 44
    c.setFillColor(SC[2])
    c.roundRect(ix, t - 4, 84, 14, 7, stroke=0, fill=1)
    text(c, ix + 42, t + 0.5, "POSSIBLE SEIZURE", "Rnd", 6, SC[0], "c", space=0.5)
    text(c, ix, t - 20, "Mom \u00b7 bedroom", "Gill", 9, HexColor("#C9C7E3"))
    # timer ring toward the 5-minute mark (steady, not pulsing)
    cx, cy, r = x + w / 2, t - 80, 42
    c.setStrokeColor(HexColor("#3A3C6B"))
    c.setLineWidth(6)
    c.circle(cx, cy, r, stroke=1, fill=0)
    c.setStrokeColor(SC[2])
    c.setLineCap(1)
    c.arc(cx - r, cy - r, cx + r, cy + r, 90, -360 * 102 / 300)
    text(c, cx, cy - 2, "01:42", "GillSB", 24, white, "c")
    text(c, cx, cy - 15, "911 at 5:00", "Gill", 7, HexColor("#C9C7E3"), "c")
    yy = cy - r - 22
    for s_ in ["Turn her onto her side", "Nothing in her mouth", "Stay with her and time it"]:
        c.setFillColor(SC[3])
        c.circle(ix + 4, yy + 3, 2.5, stroke=0, fill=1)
        text(c, ix + 12, yy, s_, "Gill", 8.4, white)
        yy -= 15
    c.setFillColor(SC[2])
    c.roundRect(ix, y + 50, iw, 24, 12, stroke=0, fill=1)
    text(c, ix + iw / 2, y + 58.5, "I'm with her", "GillSB", 8.5, SC[0], "c")
    c.setStrokeColor(HexColor("#C9C7E3"))
    c.setLineWidth(1)
    c.roundRect(ix, y + 20, iw, 22, 11, stroke=1, fill=0)
    text(c, ix + iw / 2, y + 27.5, "Call 911", "GillSB", 8.5, white, "c")


def screen_after(c, x, y, w, h):
    st = STEADY
    frame(c, x, y, w, h, HexColor("#F3F2F9"))
    ix, iw = x + 16, w - 32
    t = y + h - 70
    mark(c, st, x + w / 2, t, 16)
    text(c, x + w / 2, t - 50, "You're safe.", "GillSB", 24, st["ink"], "c")
    para(c, ix + 4, t - 72, "Anna knows and is on her way.", "Gill", 11, st["ink"], iw - 4, 14)
    c.setFillColor(SC[3])
    c.roundRect(ix, y + 74, iw, 54, 16, stroke=0, fill=1)
    text(c, ix + iw / 2, y + 96, "I'm okay", "GillSB", 16, white, "c")
    text(c, ix + iw / 2, y + 54, "Call Anna", "GillSB", 9, st["ink"], "c")
    text(c, ix + iw / 2, y + 24, "Saved to your diary: 2 min 10 s", "Gill", 6.8, st["muted"], "c")


DEVICE_CHANGES = [
    ("LED blinks 2 times a second",
     "During the 15 s countdown (device/__main__.py, esp32 main.cpp). That is under the 3 Hz limit, but swap it for a "
     "steady glow or a slow fade."),
    ("Falls are not seizures",
     "The IMU detector looks for free-fall, impact, stillness. A tonic-clonic seizure is sustained rhythmic shaking "
     "and needs its own detector; Empatica adds a skin sensor to cut false alarms."),
    ("ESP32 drops alerts offline",
     "If the relay is unreachable it goes back to Idle. Queue and retry like the Pi build, and alert caregivers when "
     "a pendant goes quiet."),
    ("No escalation yet",
     "Both firmwares wait 10 minutes for an ack and stop. The relay should re-call and roll to the next caregiver."),
    ("Keep SOS free and always on",
     "Empatica puts manual alerts behind its Plus plan. Ours should never be paywalled."),
]


def screens_page(c, page):
    st = STEADY
    c.setFillColor(st["bg"])
    c.rect(0, 0, W, H, stroke=0, fill=1)
    text(c, M, H - 50, "DIRECTION 04  \u00b7  KEY SCREENS", "Rnd", 8, st["muted"], space=1.6)
    text(c, M, H - 88, "Before, during and after", "GillSB", 34, st["ink"])
    pw, ph, gap = 150, 318, 16
    top = H - 112
    caps = [("Before: forecast", "Risk in words, the reason, how sure we are, one action, and a way to hide it."),
            ("During: caregiver", "Dim screen, steady amber timer, first-aid steps, 911 suggested at 5:00."),
            ("After: wearer", "One message, one big button. Details wait until later.")]
    for i, fn in enumerate([screen_forecast, screen_during, screen_after]):
        x = M + i * (pw + gap)
        fn(c, x, top - ph, pw, ph)
        text(c, x, top - ph - 18, caps[i][0], "GillSB", 9.5, st["ink"])
        para(c, x, top - ph - 31, caps[i][1], "Gill", 8, st["muted"], pw, 10)
    # device changes
    rx = M + 3 * (pw + gap) + 8
    rw = W - M - rx
    c.setFillColor(st["panel"])
    c.roundRect(rx, 196, rw, top - 196, 10, stroke=0, fill=1)
    label(c, st, rx + 14, top - 20, "What this means for our pendant")
    y = top - 40
    for title, body in DEVICE_CHANGES:
        c.setFillColor(SC[2])
        c.rect(rx + 14, y - 1, 2.5, 10, stroke=0, fill=1)
        text(c, rx + 22, y, title, "GillSB", 9.4, st["ink"])
        y = para(c, rx + 22, y - 12.5, body, "Gill", 8.2, st["ink"], rw - 36, 10.4) - 10
    label(c, st, rx, 176, "Pendant")
    pendant(c, st, rx + 40, 92, 26)
    para(c, rx + 84, 120, "Steady teal glow, never a blink. Amber SOS button. A soft, calm chime when help is coming.",
         "Gill", 8.4, st["ink"], rw - 84, 11)
    footer(c, st, page)


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("Lifeline Pi \u2014 Brand Directions")
    c.setAuthor("Lifeline Pi")
    cover(c)
    c.showPage()
    for i, st in enumerate(STYLES):
        style_page(c, st, i + 2)
        c.showPage()
    research_page(c, 6)
    c.showPage()
    screens_page(c, 7)
    c.showPage()
    compare(c)
    c.showPage()
    c.save()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

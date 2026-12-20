"""Build docs/Lifeline-Brand-Styles.pdf: three distinct brand directions for Lifeline Pi.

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
}
for name, (path, idx) in FONTS.items():
    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=idx))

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
    screen = HexColor("#1D2733") if k == "beacon" else HexColor("#E9DCC8") if k == "hearth" else HexColor("#0B0C0E")
    c.setFillColor(screen)
    c.roundRect(x + 6, y + 6, w - 12, h - 12, 17, stroke=0, fill=1)
    c.setFillColor(frame)
    c.roundRect(x + w / 2 - 22, y + h - 20, 44, 9, 4.5, stroke=0, fill=1)
    lock = white if k != "hearth" else st["ink"]
    text(c, x + w / 2, y + h - 52, "9:41", st["display"][0], 26, lock, "c")
    text(c, x + w / 2, y + h - 66, "Tuesday, December 22", st["body"][0], 6.5, lock, "c")
    # notification card
    cx0, cw, ch = x + 12, w - 24, 78
    cy0 = y + h - 82 - ch
    card = HexColor("#FFFFFF") if k == "beacon" else HexColor("#FFFDF8") if k == "hearth" else HexColor("#16181C")
    c.setFillColor(card)
    c.roundRect(cx0, cy0, cw, ch, 12 if k != "signal" else 3, stroke=0, fill=1)
    if k == "signal":
        c.setFillColor(col[2])
        c.rect(cx0, cy0, 3, ch, stroke=0, fill=1)
    mark(c, st, cx0 + 15, cy0 + ch - 15, 7)
    nm = "LIFELINE" if k != "hearth" else "lifeline"
    text(c, cx0 + 27, cy0 + ch - 18, nm, st["label"][0], 6, st["muted"], space=0.6)
    text(c, cx0 + cw - 8, cy0 + ch - 18, "now", st["body"][0], 6, st["muted"], "r")
    tcol = col[1] if k == "beacon" else col[0] if k == "hearth" else col[2]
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
    ok = col[2] if k == "beacon" else ok
    c.setFillColor(ok)
    c.circle(cx0 + 12, cy1 + 16, 3.5, stroke=0, fill=1)
    msg = {"beacon": "Pendant online \u00b7 battery 82%", "hearth": "Mom's pendant is happy \u00b7 82%",
           "signal": "hb ok \u00b7 batt 82% \u00b7 rssi -61"}[k]
    text(c, cx0 + 21, cy1 + 13.5, msg, st["body"][0], 6.4, st["ink"] if k != "beacon" else col[0])
    c.setFillColor(white if k != "hearth" else st["ink"])
    c.roundRect(x + w / 2 - 24, y + 12, 48, 3, 1.5, stroke=0, fill=1)


def pendant(c, st, cx, cy, r):
    col, k = st["c"], st["key"]
    body = {"beacon": HexColor("#FFFFFF"), "hearth": HexColor("#E9DCC8"), "signal": HexColor("#2A2D33")}[k]
    rim = {"beacon": col[0], "hearth": col[0], "signal": col[1]}[k]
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
    btn = col[1] if k == "beacon" else col[0] if k == "hearth" else col[2]
    c.setFillColor(btn)
    c.circle(cx, cy - r * 0.05, r * 0.52, stroke=0, fill=1)
    sos_font = st["label"][0] if k != "hearth" else "GeoB"
    text(c, cx, cy - r * 0.05 - r * 0.13, "SOS" if k != "hearth" else "help", sos_font, r * 0.36, white, "c")
    led = col[2] if k == "beacon" else col[2] if k == "hearth" else col[1]
    c.setFillColor(led)
    c.circle(cx, cy + r * 0.7, r * 0.07, stroke=0, fill=1)


def footer(c, st, page):
    col = st["muted"] if st else HexColor("#8A8F98")
    text(c, M, 22, "LIFELINE PI \u00b7 BRAND DIRECTIONS \u00b7 DECEMBER 2026", "AvMed", 6.5, col, space=1.2)
    text(c, W - M, 22, f"{page} / 5", "AvMed", 6.5, col, "r")


# ── Pages ──────────────────────────────────────────────────────────────
def cover(c):
    c.setFillColor(HexColor("#F7F6F3"))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    ink, muted = HexColor("#16181C"), HexColor("#6B6F78")
    text(c, M, H - 70, "LIFELINE PI", "AvMed", 9, muted, space=2.4)
    text(c, M, H - 120, "Three brand directions", "AvDemi", 40, ink)
    para(c, M, H - 148,
         "One product, three distinct personalities. Each direction below is a complete starting kit: logo mark, "
         "wordmark, palette, type, a caregiver alert on the phone, the pendant itself, and how the brand talks.",
         "AvReg", 11.5, muted, 520, 17)
    tw, gap, th = 216, 24, 250
    for i, st in enumerate(STYLES):
        x, y = (W - 3 * tw - 2 * gap) / 2 + i * (tw + gap), 92
        c.setFillColor(st["bg"])
        c.roundRect(x, y, tw, th, 14, stroke=0, fill=1)
        if st["key"] != "signal":
            c.setStrokeColor(st["rule"])
            c.setLineWidth(0.8)
            c.roundRect(x, y, tw, th, 14, stroke=1, fill=0)
        mark(c, st, x + tw / 2, y + th - 82, 40)
        wordmark(c, st, x + tw / 2, y + th - 150, 16)
        text(c, x + 18, y + 56, st["num"], "AvMed", 8, st["muted"], space=1.5)
        text(c, x + 18, y + 36, st["name"], st["display"][0], 20, st["ink"])
        text(c, x + 18, y + 20, st["mood"], st["body"][0], 9, st["muted"])
        for j, sw in enumerate(st["c"]):
            c.setFillColor(sw)
            c.circle(x + tw - 18 - j * 13, y + 58, 5, stroke=0, fill=1)
            c.setStrokeColor(st["rule"])
            c.setLineWidth(0.5)
            c.circle(x + tw - 18 - j * 13, y + 58, 5, stroke=1, fill=0)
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
    if st["key"] == "signal":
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
    text(c, M, H - 92, "How the three compare", "AvDemi", 30, ink)
    rows = [
        ("Feels like", ["A trusted medical service", "A family member checking in", "A hacker's open hardware project"]),
        ("Primary buyer", ["Families, clinics, senior living", "Adult children buying for a parent", "Judges, makers, self-hosters"]),
        ("Logo idea", ["Heartbeat line inside a beacon", "A heart under a roof", "Radio waves from a single point"]),
        ("Type", ["Avenir Next, geometric sans", "Georgia, warm serif", "Futura + Menlo mono"]),
        ("SOS color", ["Signal Red #E03A3E", "Terracotta #C8553D", "Alarm #FF4D2E on black"]),
        ("Strength", ["Instant credibility; easy sell to institutions",
                      "Removes the stigma of wearing an alarm",
                      "Memorable on a demo stage; tells the $0/month story"]),
        ("Watch out for", ["Can feel cold or generic next to incumbents",
                           "Risks looking less serious in an emergency",
                           "Dark UI is harder for older eyes; niche appeal"]),
    ]
    x0, lw = M, 112
    colw = (W - 2 * M - lw - 12) / 3
    y = H - 140
    for i, st in enumerate(STYLES):
        x = x0 + lw + i * (colw + 6)
        c.setFillColor(st["bg"])
        c.roundRect(x, y - 30, colw, 46, 8, stroke=0, fill=1)
        mark(c, st, x + 22, y - 7, 13)
        text(c, x + 44, y - 4, st["name"], st["display"][0], 15, st["ink"])
        text(c, x + 44, y - 17, st["mood"], st["body"][0], 7.5, st["muted"])
    y -= 52
    for name, vals in rows:
        hgt = max(len(simpleSplit(v, "AvReg", 9, colw - 16)) for v in vals) * 12.5 + 16
        c.setStrokeColor(rule)
        c.setLineWidth(0.6)
        c.line(x0, y + 4, W - M, y + 4)
        text(c, x0, y - 10, name.upper(), "AvMed", 7.5, muted, space=1.2)
        for i, v in enumerate(vals):
            para(c, x0 + lw + i * (colw + 6) + 8, y - 10, v, "AvReg", 9, ink, colw - 16, 12.5)
        y -= hgt
    c.setFillColor(HexColor("#FFFFFF"))
    c.roundRect(M, 44, W - 2 * M, 56, 8, stroke=0, fill=1)
    text(c, M + 16, 82, "SUGGESTED USE", "AvMed", 7, muted, space=1.3)
    para(c, M + 16, 67,
         "Pitch the hackathon demo in Signal, where speed and the open-hardware story win the room. If Lifeline Pi "
         "becomes a product, move to Hearth for families or Beacon for clinics and facilities.",
         "AvReg", 9, ink, W - 2 * M - 32, 12)
    footer(c, None, 5)


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("Lifeline Pi \u2014 Brand Directions")
    c.setAuthor("Lifeline Pi")
    cover(c)
    c.showPage()
    for i, st in enumerate(STYLES):
        style_page(c, st, i + 2)
        c.showPage()
    compare(c)
    c.showPage()
    c.save()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

"""Build docs/EchoStep-Market-Concepts.pdf: competitor research, market gaps and
vector-illustrated hardware concepts for EchoStep, built around a local AI voice.

Run: python3 docs/build_market_pdf.py   (needs reportlab; uses macOS system fonts)
All illustrations are drawn as vectors with reportlab primitives (no raster images).
"""
import math
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "EchoStep-Market-Concepts.pdf"
W, H = landscape(letter)
M = 36

SYS = "/System/Library/Fonts/"
for name, (path, idx) in {
    "AvBold": (SYS + "Avenir Next.ttc", 0), "AvDemi": (SYS + "Avenir Next.ttc", 2),
    "AvMed": (SYS + "Avenir Next.ttc", 5), "AvReg": (SYS + "Avenir Next.ttc", 7),
    "Mono": (SYS + "Menlo.ttc", 0), "MonoB": (SYS + "Menlo.ttc", 1),
}.items():
    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=idx))

X = HexColor
BG, INK, MUTED, RULE, PANEL = X("#F5F3EE"), X("#0F2742"), X("#5D6B7E"), X("#DCD8CF"), X("#FFFFFF")
RED, TEAL, SKY, AMBER, VIOLET = X("#E5484D"), X("#12A594"), X("#3E8EF7"), X("#F5A524"), X("#7C5CFF")
SKIN, HAIR, NAVY = X("#F0C6A2"), X("#C9C3BC"), X("#14223A")

# ── primitives ──────────────────────────────────────────────────────────


def txt(c, x, y, s, font, size, col, anchor="l", cs=0):
    w = pdfmetrics.stringWidth(s, font, size) + cs * max(len(s) - 1, 0)
    if anchor == "c":
        x -= w / 2
    elif anchor == "r":
        x -= w
    c.saveState()
    t = c.beginText(x, y)
    t.setFont(font, size)
    t.setCharSpace(cs)
    t.setFillColor(col)
    t.textLine(s)
    c.drawText(t)
    c.restoreState()
    return w


def para(c, x, y, s, font, size, col, w, lead=None):
    lead = lead or size * 1.38
    c.setFont(font, size)
    c.setFillColor(col)
    for ln in simpleSplit(s, font, size, w):
        c.drawString(x, y, ln)
        y -= lead
    return y


def label(c, x, y, s, col=MUTED, size=7.2):
    return txt(c, x, y, s.upper(), "AvDemi", size, col, cs=1.2)


def rrect(c, x, y, w, h, r, fill=None, stroke=None, lw=1, alpha=1, salpha=1):
    c.saveState()
    if fill is not None:
        c.setFillColor(fill)
        c.setFillAlpha(alpha)
    if stroke is not None:
        c.setStrokeColor(stroke)
        c.setStrokeAlpha(salpha)
        c.setLineWidth(lw)
    c.roundRect(x, y, w, h, r, stroke=int(stroke is not None), fill=int(fill is not None))
    c.restoreState()


def circ(c, x, y, r, fill=None, stroke=None, lw=1, alpha=1):
    c.saveState()
    if fill is not None:
        c.setFillColor(fill)
        c.setFillAlpha(alpha)
    if stroke is not None:
        c.setStrokeColor(stroke)
        c.setLineWidth(lw)
    c.circle(x, y, r, stroke=int(stroke is not None), fill=int(fill is not None))
    c.restoreState()


def lgrad(c, shape, x0, y0, x1, y1, cols, pos=None):
    """shape(path) adds geometry to a path; fills it with a linear gradient."""
    c.saveState()
    p = c.beginPath()
    shape(p)
    c.clipPath(p, stroke=0, fill=0)
    c.linearGradient(x0, y0, x1, y1, cols, pos, extend=True)
    c.restoreState()


def rgrad(c, shape, cx, cy, r, cols, pos=None):
    c.saveState()
    p = c.beginPath()
    shape(p)
    c.clipPath(p, stroke=0, fill=0)
    c.radialGradient(cx, cy, r, cols, pos, extend=True)
    c.restoreState()


def grad_rrect(c, x, y, w, h, r, top, bottom):
    lgrad(c, lambda p: p.roundRect(x, y, w, h, r), x, y + h, x, y, (top, bottom))


def glow(c, x, y, r, col, a=0.5, steps=14):
    c.saveState()
    c.setFillColor(col)
    for i in range(steps):
        c.setFillAlpha(a / steps)
        c.circle(x, y, r * (1 - i / steps), stroke=0, fill=1)
    c.restoreState()


def shadow(c, x, y, w, h, r, steps=7, a=0.022, dy=4):
    for i in range(steps):
        d = i * 1.6
        rrect(c, x - d, y - d - dy, w + 2 * d, h + 2 * d, r + d, fill=INK, alpha=a)


def chip(c, x, y, s, col, tcol=white, size=7.2, h=15):
    w = pdfmetrics.stringWidth(s, "AvDemi", size) + 14
    rrect(c, x, y, w, h, h / 2, fill=col)
    txt(c, x + 7, y + (h - size) / 2 + 1.4, s, "AvDemi", size, tcol)
    return w


def bubble(c, x, y, w, s, fill=PANEL, ink=INK, size=8.6, tail="bl", font="AvMed", who=None, whocol=None):
    lines = simpleSplit(s, font, size, w - 18)
    extra = 11 if who else 0
    h = len(lines) * size * 1.32 + 13 + extra
    shadow(c, x, y, w, h, 9, steps=4, a=0.03, dy=2)
    rrect(c, x, y, w, h, 9, fill=fill)
    c.saveState()
    c.setFillColor(fill)
    p = c.beginPath()
    if tail == "bl":
        p.moveTo(x + 14, y + 1); p.lineTo(x + 6, y - 8); p.lineTo(x + 26, y + 1)
    elif tail == "br":
        p.moveTo(x + w - 14, y + 1); p.lineTo(x + w - 6, y - 8); p.lineTo(x + w - 26, y + 1)
    elif tail == "tl":
        p.moveTo(x + 14, y + h - 1); p.lineTo(x + 8, y + h + 8); p.lineTo(x + 26, y + h - 1)
    elif tail == "tr":
        p.moveTo(x + w - 14, y + h - 1); p.lineTo(x + w - 8, y + h + 8); p.lineTo(x + w - 26, y + h - 1)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.restoreState()
    ty = y + h - 7 - size
    if who:
        txt(c, x + 9, ty + 1, who.upper(), "AvDemi", 6.4, whocol or MUTED, cs=1)
        ty -= extra
    c.setFont(font, size)
    c.setFillColor(ink)
    for ln in lines:
        c.drawString(x + 9, ty, ln)
        ty -= size * 1.32
    return h


def notif(c, x, y, w, title, body, accent=RED):
    lines = simpleSplit(body, "AvReg", 7.6, w - 34)
    h = 34 + len(lines) * 10
    shadow(c, x, y, w, h, 11, a=0.035)
    rrect(c, x, y, w, h, 11, fill=PANEL)
    circ(c, x + 14, y + h - 14, 6.5, fill=accent)
    heart(c, x + 14, y + h - 14.5, 6, white)
    txt(c, x + 26, y + h - 16.5, "ECHOSTEP  ·  now", "AvDemi", 6.4, MUTED)
    txt(c, x + 26, y + h - 27, title, "AvDemi", 8.4, INK)
    para(c, x + 26, y + h - 37.5, body, "AvReg", 7.6, MUTED, w - 34, 10)
    return h


def heart(c, cx, cy, s, col):
    c.saveState()
    c.setFillColor(col)
    p = c.beginPath()
    k = s / 10
    p.moveTo(cx, cy - 3.6 * k)
    p.curveTo(cx - 6 * k, cy + 0.5 * k, cx - 3.6 * k, cy + 4.6 * k, cx, cy + 2.2 * k)
    p.curveTo(cx + 3.6 * k, cy + 4.6 * k, cx + 6 * k, cy + 0.5 * k, cx, cy - 3.6 * k)
    c.drawPath(p, stroke=0, fill=1)
    c.restoreState()


def waves(c, x, y, col, n=3, r0=8, gap=6, start=-40, ext=80, lw=1.6, a=0.9):
    c.saveState()
    c.setStrokeColor(col)
    c.setLineWidth(lw)
    c.setLineCap(1)
    for i in range(n):
        r = r0 + i * gap
        c.setStrokeAlpha(a * (1 - i / (n + 0.6)))
        c.arc(x - r, y - r, x + r, y + r, start, ext)
    c.restoreState()


# ── people ──────────────────────────────────────────────────────────────


def person_stand(c, x, y, s, body=SKY, legs=NAVY):
    rrect(c, x - 10 * s, y, 8 * s, 44 * s, 4 * s, fill=legs)
    rrect(c, x + 2 * s, y, 8 * s, 44 * s, 4 * s, fill=legs)
    rrect(c, x - 21 * s, y + 46 * s, 7 * s, 32 * s, 3.5 * s, fill=body)
    rrect(c, x + 14 * s, y + 46 * s, 7 * s, 32 * s, 3.5 * s, fill=body)
    rrect(c, x - 15 * s, y + 38 * s, 30 * s, 44 * s, 11 * s, fill=body)
    circ(c, x, y + 94 * s, 11 * s, fill=HAIR)
    circ(c, x, y + 91 * s, 9.6 * s, fill=SKIN)


def person_lying(c, x, y, s, body=SKY, legs=NAVY):
    """Lying on floor at height y, head at x."""
    rrect(c, x + 46 * s, y, 44 * s, 8 * s, 4 * s, fill=legs)
    rrect(c, x + 46 * s, y + 7 * s, 40 * s, 8 * s, 4 * s, fill=legs)
    c.saveState()
    c.translate(x + 30 * s, y + 18 * s)
    c.rotate(38)
    rrect(c, 0, -3.5 * s, 28 * s, 7 * s, 3.5 * s, fill=body)
    c.restoreState()
    rrect(c, x + 10 * s, y, 42 * s, 20 * s, 9 * s, fill=body)
    circ(c, x + 2 * s, y + 10 * s, 10.5 * s, fill=HAIR)
    circ(c, x + 4 * s, y + 9.5 * s, 9 * s, fill=SKIN)


def person_sit(c, x, y, s, body=X("#E58F65"), legs=NAVY):
    """Seated facing left; x,y = seat front point."""
    rrect(c, x - 4 * s, y + 2 * s, 34 * s, 12 * s, 6 * s, fill=legs)        # thigh
    rrect(c, x - 6 * s, y - 34 * s, 11 * s, 40 * s, 5 * s, fill=legs)      # shin
    rrect(c, x - 14 * s, y - 36 * s, 18 * s, 7 * s, 3 * s, fill=INK)       # foot
    rrect(c, x + 14 * s, y + 8 * s, 28 * s, 44 * s, 11 * s, fill=body)     # torso
    rrect(c, x + 2 * s, y + 18 * s, 22 * s, 8 * s, 4 * s, fill=body)       # forearm
    circ(c, x + 26 * s, y + 66 * s, 11 * s, fill=HAIR)
    circ(c, x + 24 * s, y + 63 * s, 9.6 * s, fill=SKIN)


# ── chrome ──────────────────────────────────────────────────────────────


def page_bg(c, n, section):
    c.setFillColor(BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    circ(c, M + 6, H - 26, 6, fill=RED)
    heart(c, M + 6, H - 26.5, 6, white)
    txt(c, M + 18, H - 29, "ECHOSTEP", "AvBold", 8, INK, cs=1.6)
    txt(c, M + 74, H - 29, "·  MARKET GAPS & HARDWARE CONCEPTS", "AvMed", 7.5, MUTED, cs=1)
    txt(c, W - M, H - 29, section.upper(), "AvDemi", 7.2, MUTED, "r", cs=1.2)
    c.setStrokeColor(RULE)
    c.setLineWidth(0.6)
    c.line(M, H - 38, W - M, H - 38)
    txt(c, W - M, 18, f"{n:02d}", "AvDemi", 7.5, MUTED, "r")
    txt(c, M, 18, "Research compiled Dec 2026. Prices are list/reported figures from cited sources; BOM and retail targets are estimates.", "AvReg", 6.6, MUTED)


def title(c, kicker, head, sub=None, y=H - 72):
    label(c, M, y + 12, kicker, RED)
    txt(c, M, y - 14, head, "AvBold", 24, INK)
    if sub:
        para(c, M, y - 32, sub, "AvReg", 10, MUTED, W - 2 * M)


def panel_bg(c, x, y, w, h, top=X("#EAF0F8"), bottom=X("#F8F6F1"), r=16):
    shadow(c, x, y, w, h, r, a=0.018)
    grad_rrect(c, x, y, w, h, r, top, bottom)


# ── illustrations (each draws inside x,y,w,h) ───────────────────────────


def device_core(c, cx, by, s=1.0):
    """Tabletop AI hub: fabric cylinder, violet halo ring, big red help button."""
    w, h = 96 * s, 112 * s
    x = cx - w / 2
    glow(c, cx, by + h * 0.55, 120 * s, VIOLET, a=0.22)
    rrect(c, x + 4 * s, by - 5 * s, w - 8 * s, 10 * s, 5 * s, fill=INK, alpha=0.12)
    lgrad(c, lambda p: p.roundRect(x, by, w, h, 30 * s), x, by, x + w, by,
          (X("#E4E0DA"), X("#FBFAF8"), X("#D8D3CC")), (0, 0.45, 1))
    c.saveState()
    c.setFillColor(X("#A8A29A"))
    for row in range(7):
        for col in range(9):
            px = x + 13 * s + col * 8.8 * s + (4.4 * s if row % 2 else 0)
            py = by + 14 * s + row * 7 * s
            if px < x + w - 10 * s:
                c.setFillAlpha(0.55)
                c.circle(px, py, 1.25 * s, stroke=0, fill=1)
    c.restoreState()
    # halo ring top
    c.saveState()
    lgrad(c, lambda p: p.roundRect(x + 6 * s, by + h - 16 * s, w - 12 * s, 9 * s, 4.5 * s),
          x, 0, x + w, 0, (VIOLET, X("#B9A8FF"), VIOLET))
    c.restoreState()
    glow(c, cx, by + h - 11 * s, 40 * s, VIOLET, a=0.35)
    # help button
    circ(c, cx, by + 76 * s, 15 * s, fill=X("#F4F1EC"))
    rgrad(c, lambda p: p.circle(cx, by + 76 * s, 12 * s), cx - 3 * s, by + 80 * s, 14 * s, (X("#FF7A7E"), RED))
    heart(c, cx, by + 75.5 * s, 9 * s, white)


def ill_core(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#EFEAF9"), X("#F8F6F1"))
    fy = y + 70
    rrect(c, x, y, w, fy - y + 8, 16, fill=X("#E9E2D6"))
    c.setFillColor(X("#E9E2D6"))
    c.rect(x, fy - 10, w, 18, stroke=0, fill=1)
    # window
    rrect(c, x + w - 150, y + h - 150, 118, 96, 6, fill=X("#DCE8F6"))
    rrect(c, x + w - 150, y + h - 150, 118, 96, 6, stroke=PANEL, lw=5)
    c.setStrokeColor(PANEL); c.setLineWidth(3)
    c.line(x + w - 91, y + h - 150, x + w - 91, y + h - 54)
    # side table
    tx = x + 70
    rrect(c, tx, fy + 62, 130, 9, 3, fill=X("#B07A55"))
    rrect(c, tx + 10, fy, 7, 62, 3, fill=X("#9A6846"))
    rrect(c, tx + 113, fy, 7, 62, 3, fill=X("#9A6846"))
    device_core(c, tx + 65, fy + 71, 0.92)
    waves(c, tx + 114, fy + 136, VIOLET, n=3, r0=10, gap=8, start=-35, ext=70)
    # armchair + person
    ax = x + w - 170
    rrect(c, ax + 50, fy + 30, 92, 120, 24, fill=X("#4F6D8F"))
    rrect(c, ax + 10, fy + 24, 128, 40, 14, fill=X("#5C7CA0"))
    rrect(c, ax + 2, fy + 24, 26, 70, 12, fill=X("#4A678A"))
    rrect(c, ax + 120, fy + 24, 26, 70, 12, fill=X("#4A678A"))
    rrect(c, ax + 14, fy, 8, 26, 3, fill=INK)
    rrect(c, ax + 126, fy, 8, 26, 3, fill=INK)
    person_sit(c, ax + 34, fy + 62, 1.05)
    rrect(c, ax + 2, fy + 24, 26, 70, 12, fill=X("#4A678A"))
    # dialogue
    bubble(c, x + w - 178, y + h - 62, 160, "I feel a bit dizzy this morning.",
           tail="bl", who="Margaret", whocol=MUTED)
    bubble(c, x + 16, y + h - 84, 196,
           "Let's sit for a minute and sip some water. Your blood-pressure pill was at 8. Want me to tell Sarah?",
           fill=VIOLET, ink=white, tail="br", who="EchoStep · on-device", whocol=X("#E3DBFF"))
    cx = x + 18
    for s, col in (("Local LLM", VIOLET), ("No cloud audio", INK), ("Works offline", TEAL)):
        cx += chip(c, cx, y + 16, s, col) + 6


def device_halo(c, cx, cy, s=1.0):
    rrect(c, cx - 6 * s, cy, 12 * s, 6 * s, 2, fill=X("#CFCAC2"))
    lgrad(c, lambda p: p.ellipse(cx - 40 * s, cy - 22 * s, 80 * s, 30 * s), cx, cy + 8 * s, cx, cy - 22 * s,
          (X("#FFFFFF"), X("#D9D5CF")))
    c.saveState()
    c.setStrokeColor(VIOLET); c.setLineWidth(2.2 * s)
    c.ellipse(cx - 26 * s, cy - 18 * s, cx + 26 * s, cy - 10 * s, stroke=1, fill=0)
    c.restoreState()
    glow(c, cx, cy - 16 * s, 26 * s, VIOLET, a=0.4)


def ill_halo(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#E8EFF8"), X("#F7F4EE"))
    fy = y + 64
    c.saveState()
    p = c.beginPath(); p.roundRect(x, y, w, h, 16); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(X("#DCE3EC")); c.rect(x, y + h - 26, w, 26, stroke=0, fill=1)
    c.setFillColor(X("#E6DCCB")); c.rect(x, y, w, fy - y, stroke=0, fill=1)
    nx, ny = x + w * 0.44, y + h - 26
    for i, r in enumerate((300, 240, 180, 120)):
        c.setFillColor(SKY); c.setFillAlpha(0.05 + i * 0.012)
        c.wedge(nx - r, ny - r, nx + r, ny + r, 232, 76, stroke=0, fill=1)
    c.setStrokeColor(SKY); c.setDash(2, 4); c.setLineWidth(0.9)
    for r in (90, 150, 210, 270):
        c.setStrokeAlpha(0.55)
        c.arc(nx - r, ny - r, nx + r, ny + r, 232, 76)
    c.restoreState()
    device_halo(c, nx, ny, 1.0)
    # sofa
    sx = x + 18
    rrect(c, sx, fy + 26, 120, 56, 14, fill=X("#7C93AE"))
    rrect(c, sx - 4, fy + 6, 128, 34, 12, fill=X("#8CA3BE"))
    rrect(c, sx + 4, fy - 4, 6, 12, 2, fill=INK); rrect(c, sx + 110, fy - 4, 6, 12, 2, fill=INK)
    # lamp
    rrect(c, x + w - 46, fy, 26, 5, 2, fill=INK)
    rrect(c, x + w - 35, fy + 4, 4, 100, 2, fill=INK)
    c.saveState(); c.setFillColor(X("#F6D9A0"))
    p = c.beginPath(); p.moveTo(x + w - 54, fy + 104); p.lineTo(x + w - 12, fy + 104); p.lineTo(x + w - 22, fy + 134); p.lineTo(x + w - 44, fy + 134); p.close()
    c.drawPath(p, stroke=0, fill=1); c.restoreState()
    glow(c, x + w - 33, fy + 110, 50, AMBER, a=0.25)
    # person on floor + radar point cloud
    px, py = x + w * 0.38, fy + 2
    person_lying(c, px, py, 1.15)
    c.saveState(); c.setFillColor(SKY)
    import random
    rnd = random.Random(7)
    for _ in range(46):
        c.setFillAlpha(0.75)
        c.circle(px - 8 + rnd.random() * 112, py + rnd.random() * 26, 1.3, stroke=0, fill=1)
    c.restoreState()
    bubble(c, nx + 34, y + h - 112, 176, "Margaret, I saw you go down. Are you hurt? Just say yes or no.",
           fill=VIOLET, ink=white, tail="tl", who="EchoStep", whocol=X("#E3DBFF"))
    bubble(c, px + 112, py + 44, 120, "My hip... I can't get up.", tail="bl", who="Margaret")
    notif(c, x + 16, y + h - 112, 176, "Fall · Living room",
          "Margaret says hip pain, can't stand. Calling Sarah now.")


def ill_tide(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#E3F3F0"), X("#F4F8F7"))
    fy = y + 62
    c.saveState()
    p = c.beginPath(); p.roundRect(x, y, w, h, 16); c.clipPath(p, stroke=0, fill=0)
    c.setStrokeColor(X("#C7E2DC")); c.setLineWidth(0.8)
    for i in range(int(w / 26) + 1):
        c.line(x + i * 26, fy, x + i * 26, y + h)
    for j in range(int((h - 62) / 26) + 1):
        c.line(x, fy + j * 26, x + w, fy + j * 26)
    c.setFillColor(X("#BFD9D3")); c.rect(x, y, w, fy - y, stroke=0, fill=1)
    c.restoreState()
    # toilet
    tx = x + 34
    rrect(c, tx, fy + 70, 46, 58, 8, fill=PANEL, stroke=X("#AFCBC4"))
    rrect(c, tx + 4, fy + 38, 78, 26, 12, fill=PANEL, stroke=X("#AFCBC4"))
    rrect(c, tx + 18, fy, 40, 40, 8, fill=PANEL, stroke=X("#AFCBC4"))
    # shower
    gx = x + w - 168
    rrect(c, gx, fy, 150, h - 110, 4, fill=X("#D8F0EC"), alpha=0.7, stroke=X("#9CCFC5"), lw=1.4)
    c.saveState(); c.setStrokeColor(X("#8A9BA8")); c.setLineWidth(4); c.setLineCap(1)
    c.line(gx + 120, fy + h - 120, gx + 120, fy + h - 150); c.line(gx + 120, fy + h - 150, gx + 92, fy + h - 150)
    c.restoreState()
    rrect(c, gx + 72, fy + h - 160, 38, 12, 6, fill=X("#8A9BA8"))
    c.saveState(); c.setStrokeColor(SKY); c.setLineWidth(1.3); c.setLineCap(1)
    for i in range(9):
        for j in range(5):
            xx = gx + 76 + i * 4 + (j % 2) * 2 - j * 3
            yy = fy + h - 176 - j * 24 - (i % 3) * 6
            c.setStrokeAlpha(0.6)
            c.line(xx, yy, xx - 2, yy - 8)
    c.restoreState()
    person_stand(c, gx + 70, fy + 6, 1.0, body=X("#9FC7E8"), legs=X("#9FC7E8"))
    # zones
    c.saveState(); c.setStrokeColor(TEAL); c.setDash(4, 3); c.setLineWidth(1.3)
    c.ellipse(gx + 8, fy - 24, gx + 144, fy + 6, stroke=1, fill=0)
    c.ellipse(tx - 16, fy - 24, tx + 96, fy + 4, stroke=1, fill=0)
    c.restoreState()
    txt(c, gx + 76, y + 14, "SHOWER ZONE", "AvDemi", 6.5, TEAL, "c", cs=1)
    txt(c, tx + 40, y + 14, "TOILET ZONE", "AvDemi", 6.5, TEAL, "c", cs=1)
    # pod
    px, py = x + w * 0.42, fy + 150
    glow(c, px + 27, py + 27, 70, TEAL, a=0.3)
    shadow(c, px, py, 54, 54, 14)
    lgrad(c, lambda p: p.roundRect(px, py, 54, 54, 14), px, py + 54, px, py, (PANEL, X("#E1E6E5")))
    c.saveState(); c.setStrokeColor(TEAL); c.setLineWidth(3); c.circle(px + 27, py + 30, 14, stroke=1, fill=0); c.restoreState()
    for i in range(5):
        circ(c, px + 17 + i * 5, py + 9, 1.1, fill=MUTED)
    waves(c, px - 4, py + 30, TEAL, start=140, ext=80)
    # night path
    for i in range(5):
        glow(c, x + 120 + i * 30, fy - 30 + i * 2, 16, AMBER, a=0.35)
    bubble(c, x + 14, y + h - 104, 150,
           "The water's been running 25 minutes and you haven't moved. Are you okay in there?",
           fill=VIOLET, ink=white, tail="br", who="Tide", whocol=X("#E3DBFF"))


def ill_charm(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#F3ECE6"), X("#FAF8F4"))
    cx, cy = x + w * 0.38, y + h * 0.48
    glow(c, cx, cy, 150, RED, a=0.12)
    # chain
    c.saveState(); c.setStrokeColor(X("#B9AE9F")); c.setLineWidth(1.6); c.setDash(2.4, 1.6)
    p = c.beginPath(); p.moveTo(cx - 6, cy + 74)
    p.curveTo(cx - 60, cy + 120, cx - 110, cy + 160, cx - 130, y + h - 6); c.drawPath(p, stroke=1, fill=0)
    p = c.beginPath(); p.moveTo(cx + 6, cy + 74)
    p.curveTo(cx + 60, cy + 120, cx + 110, cy + 160, cx + 130, y + h - 6); c.drawPath(p, stroke=1, fill=0)
    c.restoreState()
    c.saveState(); c.setStrokeColor(X("#B9AE9F")); c.setLineWidth(3)
    c.circle(cx, cy + 74, 7, stroke=1, fill=0); c.restoreState()
    # pebble
    for i in range(8):
        rrect(c, cx - 56 - i, cy - 72 - i - 6, 112 + 2 * i, 140 + 2 * i, 56 + i, fill=INK, alpha=0.02)
    lgrad(c, lambda p: p.roundRect(cx - 56, cy - 72, 112, 140, 56), cx - 56, cy + 68, cx + 56, cy - 72,
          (X("#FFFFFF"), X("#F1ECE6"), X("#CFC6BB")), (0, 0.5, 1))
    c.saveState(); c.setStrokeColor(X("#FFFFFF")); c.setStrokeAlpha(0.9); c.setLineWidth(1.2)
    c.roundRect(cx - 50, cy - 66, 100, 128, 50, stroke=1, fill=0); c.restoreState()
    circ(c, cx, cy - 4, 30, fill=X("#EDE7E0"))
    rgrad(c, lambda p: p.circle(cx, cy - 4, 25), cx - 6, cy + 4, 30, (X("#FF8A8D"), RED))
    heart(c, cx, cy - 5, 18, white)
    c.saveState(); c.setStrokeColor(VIOLET); c.setLineWidth(1.4); c.setStrokeAlpha(0.8)
    c.arc(cx - 36, cy - 40, cx + 36, cy + 32, 200, 140); c.restoreState()
    for i in range(4):
        circ(c, cx - 9 + i * 6, cy + 46, 1.2, fill=MUTED)
    # variants
    vx = x + w - 92
    c.saveState(); c.setStrokeColor(X("#CDBFAE")); c.setLineWidth(7)
    c.ellipse(vx - 40, y + h - 118, vx + 40, y + h - 70, stroke=1, fill=0); c.restoreState()
    lgrad(c, lambda p: p.roundRect(vx - 16, y + h - 82, 32, 22, 11), vx, y + h - 60, vx, y + h - 82, (PANEL, X("#D5CCC1")))
    circ(c, vx, y + h - 71, 5, fill=RED)
    txt(c, vx, y + h - 136, "BRACELET CLASP", "AvDemi", 6.5, MUTED, "c", cs=1)
    c.saveState(); c.setStrokeColor(X("#CDBFAE")); c.setLineWidth(6)
    c.circle(vx, y + h - 190, 22, stroke=1, fill=0); c.restoreState()
    lgrad(c, lambda p: p.roundRect(vx - 12, y + h - 176, 24, 16, 8), vx, y + h - 160, vx, y + h - 176, (PANEL, X("#D5CCC1")))
    circ(c, vx, y + h - 168, 3.5, fill=RED)
    txt(c, vx, y + h - 226, "RING", "AvDemi", 6.5, MUTED, "c", cs=1)
    # callouts
    def call(px, py, lx, ly, s, anchor="l"):
        c.saveState(); c.setStrokeColor(MUTED); c.setLineWidth(0.6)
        c.line(px, py, lx, ly); c.restoreState()
        circ(c, px, py, 2.2, fill=INK)
        txt(c, lx + (4 if anchor == "l" else -4), ly - 3, s, "AvMed", 7.8, INK, anchor)
    call(cx + 22, cy - 4, cx + 96, cy - 30, "Hold: talk to EchoStep")
    call(cx + 36, cy - 40, cx + 96, cy - 62, "Mic + haptic, IP68 shower-safe")
    call(cx - 40, cy + 30, cx - 70, cy + 104, "BLE only: no SIM, no fee", "r")
    call(cx - 30, cy - 56, cx - 70, cy - 104, "Self-tests daily", "r")
    cxx = x + 18
    for s, col in (("$49 target", RED), ("Months of battery", INK), ("Jewelry, not medical", AMBER)):
        cxx += chip(c, cxx, y + 16, s, col) + 6


def ill_night(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#1B2A4A"), X("#2C3E63"))
    fy = y + 60
    c.saveState(); p = c.beginPath(); p.roundRect(x, y, w, h, 16); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(X("#223354")); c.rect(x, y, w, fy - y, stroke=0, fill=1)
    c.restoreState()
    # window + moon
    wx, wy = x + 40, y + h - 130
    rrect(c, wx, wy, 90, 90, 6, fill=X("#30476F"))
    circ(c, wx + 56, wy + 56, 15, fill=X("#F4E7C1"))
    circ(c, wx + 63, wy + 61, 13, fill=X("#30476F"))
    for sx, sy in ((wx + 20, wy + 70), (wx + 30, wy + 30), (wx + 74, wy + 22)):
        circ(c, sx, sy, 1.3, fill=white)
    rrect(c, wx, wy, 90, 90, 6, stroke=X("#4B6290"), lw=4)
    # door
    dx = x + w - 66
    rrect(c, dx, fy, 50, 150, 3, fill=X("#344B74"))
    circ(c, dx + 9, fy + 72, 2.4, fill=AMBER)
    # bed
    bx = x + 40
    rrect(c, bx, fy, 16, 120, 6, fill=X("#5A4636"))
    rrect(c, bx + 10, fy + 30, 220, 34, 10, fill=X("#DCE2EC"))
    rrect(c, bx + 18, fy + 64, 54, 16, 8, fill=PANEL)
    circ(c, bx + 44, fy + 82, 10, fill=HAIR); circ(c, bx + 46, fy + 79, 8.6, fill=SKIN)
    lgrad(c, lambda p: p.roundRect(bx + 60, fy + 58, 170, 26, 12), bx, fy + 84, bx, fy + 58, (X("#8BA6D6"), X("#6683B8")))
    rrect(c, bx + 222, fy, 10, 66, 4, fill=X("#5A4636"))
    rrect(c, bx + 4, fy, 8, 30, 3, fill=X("#5A4636"))
    # sensor strip
    rrect(c, bx + 40, fy + 25, 160, 6, 3, fill=TEAL)
    glow(c, bx + 120, fy + 28, 60, TEAL, a=0.25)
    # bedside node
    nx = bx + 248
    rrect(c, nx, fy, 54, 70, 4, fill=X("#5A4636"))
    glow(c, nx + 27, fy + 86, 70, AMBER, a=0.35)
    lgrad(c, lambda p: p.roundRect(nx + 10, fy + 70, 34, 34, 12), nx, fy + 104, nx, fy + 70, (PANEL, X("#D6D2CC")))
    c.saveState(); c.setStrokeColor(AMBER); c.setLineWidth(2.2); c.circle(nx + 27, fy + 87, 8, stroke=1, fill=0); c.restoreState()
    # path lights
    for i in range(3):
        glow(c, nx + 64 + i * 15, fy - 22 + i * 3, 11, AMBER, a=0.55)
    # trace card
    tx, ty = x + w - 210, y + h - 82
    rrect(c, tx, ty, 186, 60, 10, fill=X("#0F1B31"), alpha=0.85)
    txt(c, tx + 10, ty + 46, "BED SENSOR · 02:14", "AvDemi", 6.4, X("#9FB3D8"), cs=1)
    c.saveState(); c.setStrokeColor(TEAL); c.setLineWidth(1.3)
    p = c.beginPath(); p.moveTo(tx + 10, ty + 22)
    for i in range(1, 84):
        xx = tx + 10 + i * 2
        amp = 4 if i < 40 else 12
        p.lineTo(xx, ty + 22 + amp * math.sin(i * (0.6 if i < 40 else 1.7)))
    c.drawPath(p, stroke=1, fill=0); c.restoreState()
    txt(c, tx + 10, ty + 6, "Rhythmic motion 40 s: checking in", "AvMed", 7, white)
    bubble(c, x + 150, y + h - 160, 196,
           "You've been up a while. I've lit the path; the bathroom's to your right.",
           fill=VIOLET, ink=white, tail="bl", who="Nightline", whocol=X("#E3DBFF"))


def ill_stride(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#EAF5EE"), X("#F8F6F1"))
    ix, iy = x + 46, y + 40
    def foot(p):
        p.moveTo(ix + 52, iy)
        p.curveTo(ix + 92, iy, ix + 100, iy + 70, ix + 98, iy + 140)
        p.curveTo(ix + 96, iy + 210, ix + 108, iy + 260, ix + 70, iy + 282)
        p.curveTo(ix + 34, iy + 296, ix + 6, iy + 270, ix + 6, iy + 220)
        p.curveTo(ix + 6, iy + 160, ix + 26, iy + 120, ix + 18, iy + 70)
        p.curveTo(ix + 12, iy + 20, ix + 26, iy, ix + 52, iy)
        p.close()
    c.saveState(); c.setFillColor(INK); c.setFillAlpha(0.06); c.translate(3, -4)
    p = c.beginPath(); foot(p); c.drawPath(p, stroke=0, fill=1); c.restoreState()
    lgrad(c, foot, ix, iy + 290, ix + 100, iy, (X("#FFFFFF"), X("#E2E8E4")))
    c.saveState(); p = c.beginPath(); foot(p); c.clipPath(p, stroke=0, fill=0)
    for (px, py, r, col) in ((ix + 52, iy + 40, 34, RED), (ix + 66, iy + 210, 30, AMBER),
                             (ix + 30, iy + 196, 24, AMBER), (ix + 64, iy + 262, 16, TEAL), (ix + 74, iy + 130, 20, TEAL)):
        glow(c, px, py, r, col, a=0.85, steps=16)
    c.restoreState()
    for (px, py) in ((ix + 52, iy + 40), (ix + 66, iy + 210), (ix + 30, iy + 196), (ix + 64, iy + 262), (ix + 74, iy + 130)):
        circ(c, px, py, 2.2, fill=INK)
    txt(c, ix + 52, iy - 14, "PRESSURE + IMU INSOLE", "AvDemi", 6.5, MUTED, "c", cs=1)
    # chart
    gx, gy, gw, gh = x + 190, y + 60, w - 214, 150
    rrect(c, gx, gy, gw, gh, 12, fill=PANEL)
    label(c, gx + 12, gy + gh - 18, "Steadiness score · 12 weeks", MUTED, 6.6)
    vals = [82, 83, 81, 82, 80, 79, 77, 76, 73, 71, 69, 66]
    def pt(i, v):
        return gx + 18 + i * (gw - 36) / 11, gy + 16 + (v - 55) / 35 * (gh - 50)
    c.saveState(); c.setStrokeColor(RED); c.setDash(3, 3); c.setLineWidth(0.9)
    _, ty = pt(0, 72); c.line(gx + 12, ty, gx + gw - 12, ty); c.restoreState()
    txt(c, gx + gw - 14, ty + 4, "fall-risk line", "AvMed", 6.4, RED, "r")
    pts = [pt(i, v) for i, v in enumerate(vals)]
    lgrad(c, lambda p: (p.moveTo(pts[0][0], gy + 16), [p.lineTo(*q) for q in pts], p.lineTo(pts[-1][0], gy + 16), p.close()),
          0, gy + gh, 0, gy, (X("#C9EEE6"), PANEL))
    c.saveState(); c.setStrokeColor(TEAL); c.setLineWidth(2); c.setLineJoin(1)
    p = c.beginPath(); p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, stroke=1, fill=0); c.restoreState()
    circ(c, pts[-1][0], pts[-1][1], 4, fill=RED)
    txt(c, gx + 12, gy + 4, "Illustrative data", "AvReg", 6, MUTED)
    bubble(c, x + 190, gy + gh + 22, w - 214,
           "Your walks have been slower this month. Want me to book the balance class Dr. Lee mentioned?",
           fill=VIOLET, ink=white, tail="bl", who="EchoStep", whocol=X("#E3DBFF"))


def ill_airguard(c, x, y, w, h):
    panel_bg(c, x, y, w, h, X("#FBF0DF"), X("#F8F6F1"))
    fy = y + 92
    c.setStrokeColor(RULE); c.setLineWidth(1)
    c.line(x + 20, fy, x + w - 20, fy)
    person_stand(c, x + 90, fy, 1.6, body=X("#6B8FB8"))
    rrect(c, x + 64, fy + 64, 52, 12, 5, fill=AMBER)
    circ(c, x + 90, fy + 70, 4, fill=RED)
    txt(c, x + 90, fy - 16, "BELT, WORN DAILY", "AvDemi", 6.5, MUTED, "c", cs=1)
    # falling figure
    c.saveState(); c.translate(x + 270, fy + 8); c.rotate(-32)
    person_stand(c, 0, 0, 1.6, body=X("#6B8FB8"))
    for (ox, oy, rw, rh) in ((-40, 50, 28, 40), (12, 50, 28, 40), (-24, 46, 48, 26)):
        rrect(c, ox, oy, rw, rh, 13, fill=X("#FFE3B0"), stroke=AMBER, lw=1.6, alpha=0.95)
    c.restoreState()
    c.saveState(); c.setStrokeColor(AMBER); c.setLineWidth(1.6); c.setLineCap(1)
    for i in range(3):
        c.line(x + 196 + i * 6, fy + 140 - i * 22, x + 222 + i * 6, fy + 132 - i * 22)
    c.restoreState()
    txt(c, x + 290, fy - 16, "AIRBAGS FIRE MID-FALL", "AvDemi", 6.5, MUTED, "c", cs=1)
    # timeline
    tx, ty = x + 22, y + 26
    steps = [("Detect", RED), ("Inflate", AMBER), ("Cushion", TEAL), ("Voice check-in", VIOLET)]
    seg = (w - 44) / 4
    for i, (s, col) in enumerate(steps):
        rrect(c, tx + i * seg, ty, seg - 6, 24, 12, fill=col)
        txt(c, tx + i * seg + (seg - 6) / 2, ty + 8, s, "AvDemi", 7.6, white, "c")
    bubble(c, x + w - 210, y + h - 92, 190, "You're cushioned. Stay still a moment. Anything hurt?",
           fill=VIOLET, ink=white, tail="bl", who="EchoStep", whocol=X("#E3DBFF"))


ILLS = {"core": ill_core, "halo": ill_halo, "tide": ill_tide, "charm": ill_charm,
        "night": ill_night, "stride": ill_stride, "air": ill_airguard}

# ── content ─────────────────────────────────────────────────────────────

CONCEPTS = [
    dict(key="core", num="01", name="CORE", accent=VIOLET,
         line="The private AI voice that lives in the home",
         gap="Gap 7: lonely, unheard, cloud-only AI",
         what="A tabletop hub running a streaming speech model fully on-device. It holds the conversation, the memory and the "
              "safety logic for every EchoStep sensor in the house. A big physical help button stays on top for anyone who will not talk to a machine.",
         why=[("Safety + companion in one box", "ElliQ is a companion with no fall sensing; PERS bases are dumb speakerphones."),
              ("Nothing leaves the house", "No cloud audio from bedrooms and bathrooms; it keeps working when the internet is down."),
              ("No per-minute AI bill", "Local inference makes a $0 required monthly fee possible.")],
         ai="Daily check-ins, medication nudges, conversation, triage after an alert, and long-term voice-change trends (flagged to family, never a diagnosis).",
         hw="Edge AI board (Jetson Orin Nano class or Pi 5 + Hailo-10H), 4-mic array, 5 W speaker, LTE-M fallback, 8 h battery.",
         price="$249", bom="$110–160",
         comp=("ElliQ (Intuition Robotics)", "$249.99 enrollment + $49.99–59.99/mo (lease)",
               "AI companion for older adults, cloud-based conversation and check-ins.",
               "Ours is local and private, detects emergencies, and has no required subscription."),
         non=("Alexa Emergency Assist (Echo)", "$5.99/mo on an Echo",
              "Say 'Alexa, call for help' to reach an agent; smoke and CO alarm listening.",
              "Voice only, no fall detection, cloud audio; we own the whole safety loop.")),
    dict(key="halo", num="02", name="HALO", accent=SKY,
         line="A ceiling node that sees falls without a camera or a wearable",
         gap="Gaps 1 & 2: the button nobody wears; the long lie",
         what="A small ceiling or high-wall puck with 60 GHz mmWave radar, a far-field mic and a speaker. It tracks posture as a "
              "point cloud (no images), spots a fall, and the Core's voice talks to the person right where they are lying.",
         why=[("Works when nothing is worn", "Only 18% of owners wear their device all the time."),
              ("Talks to you on the floor", "Reassures, triages and stays on the line; a pendant just beeps."),
              ("Privacy by physics", "Radar sees no faces; fine for bedrooms and bathrooms.")],
         ai="Speaker and mic in every room give the Core 'ears' everywhere; the radar event starts the conversation.",
         hw="ESP32-S3, 60 GHz fall-capable mmWave module, MEMS mic, 2 W speaker, violet status ring, USB-C or ceiling power.",
         price="$79 / room", bom="$25–40",
         comp=("Vayyar Care", "~$250 per sensor, ~3 per home (reported)",
               "4D radar fall detection wired into nurse-call systems; sold mostly to care communities.",
               "One third of the price, consumer install, and it talks back."),
         non=("Aqara Presence Sensor FP2", "~$84 (Best Buy listing)",
              "Smart-home mmWave presence sensor; fall detection only when ceiling-mounted.",
              "Proves cheap radar exists, but no voice, no care chain and no medical-grade flow.")),
    dict(key="tide", num="03", name="TIDE", accent=TEAL,
         line="A waterproof bathroom guardian for the shower and toilet",
         gap="Gap 3: the bathroom blind spot",
         what="An IP67 wall pod with radar zones for the shower and toilet, an amber night path, and voice. It knows normal routines, "
              "so a long silence with the water running or no movement on the toilet starts a check-in.",
         why=[("Covers the riskiest room", "Bathroom falls are twice as likely to injure as living-room falls."),
              ("No reaching for a cord", "Wall buttons and pull-cords fail when you cannot reach them."),
              ("Routine-aware", "It learns how long a shower usually takes, so it can ask before something is wrong.")],
         ai="Short, calm prompts tuned for a noisy, echoey room; 'yes', 'no' and 'help' work over running water.",
         hw="Halo electronics in a sealed IP67 shell, hydrophobic mic membrane, amber LED strip, 2-year battery or 5 V.",
         price="$99", bom="$35–50",
         comp=("Wall SOS buttons from monitored PERS", "Add-ons to $25–60/mo plans",
               "Fixed waterproof buttons from Bay Alarm, MobileHelp, Medical Guardian and others.",
               "Ours needs no reach or press and notices a fall in the shower on its own."),
         non=("Grab bars and motion night lights", "Commodity hardware",
              "Prevention hardware that lowers risk but cannot raise an alarm.",
              "Bundle them: Tide's night path replaces the night light.")),
    dict(key="charm", num="04", name="CHARM", accent=RED,
         line="The $49 wearable that is jewelry first and an alarm second",
         gap="Gap 8: the $50 Amazon copycats",
         what="A pebble pendant, bracelet clasp or ring. BLE only, with no SIM, so it is cheap, tiny and lasts months. It relays a press "
              "or a fall to the Core or the family's phone, and 'hold to talk' opens a voice channel through the nearest Halo.",
         why=[("Matches Amazon on price", "Same $49 shelf price, but part of a system that verifies itself."),
              ("Does not look medical", "Non-users cite not wanting 'something that looks like a medical device'."),
              ("Never silently dead", "Daily self-test and battery report in the family app.")],
         ai="Its press starts the same voice triage as a radar alert, so the person is never left with just a beep.",
         hw="nRF52/ESP32-C6 BLE SoC, 6-axis IMU, haptic motor, PDM mic, CR2032 or tiny Li-ion, IP68 resin shell.",
         price="$49", bom="$8–14",
         comp=("Amazon/Walmart SOS pendants · SkyAngel911FD", "$20–110 no-fee units; SkyAngel ~$170",
               "4G or RF buttons that call family or 911; reviewers rarely test them and fall detection is often too sensitive.",
               "Ours is cheaper to make, prettier, self-testing and part of a whole-home system."),
         non=("Apple Watch", "No monthly fee for fall alerts",
              "Strong fall detection with no fee, but costly, needs daily charging, and many seniors will not wear one.",
              "EchoStep integrates: Apple Watch users can join the same alert chain.")),
    dict(key="night", num="05", name="NIGHTLINE", accent=AMBER,
         line="Night-time safety: bed exits, wandering and seizure-like motion",
         gap="Gaps 2 & 6: night falls and no prevention",
         what="An under-mattress motion and heart-rate strip plus a bedside node. It lights a path when you get up, notices if you do not "
              "come back, and flags rhythmic motion patterns for a caregiver check. Launch as a wellness product; seizure claims come later.",
         why=[("Nothing worn to bed", "Sleep discomfort is a top reason people take pendants off."),
              ("Prevents as well as alerts", "Path lighting at the moment of a bed exit."),
              ("Huge price gap", "Clinical seizure monitors cost thousands.")],
         ai="Whispered, low-light prompts at night; it can wake a caregiver's phone, not the whole house.",
         hw="Piezo/BCG strip, ESP32-S3, amber LED ring, floor-path LED pucks, speaker; same Core voice.",
         price="$129", bom="$30–45",
         comp=("NightWatch (LivAssured)", "AUD $2,495; US version is Rx-only",
               "Armband for nocturnal seizures: 85% of night seizures, 96% of tonic-clonic in a Dutch study.",
               "Ours is an affordable whole-night safety layer, not a medical seizure device (yet)."),
         non=("Empatica EpiMonitor", "Rx required; about one week of battery",
              "FDA-cleared wrist monitor for generalized tonic-clonic seizures.",
              "Partner path: ingest their alerts into the EchoStep voice and caregiver chain.")),
    dict(key="stride", num="06", name="STRIDE", accent=TEAL,
         line="Smart insoles that predict a fall weeks before it happens",
         gap="Gap 6: everyone detects, no one prevents",
         what="Pressure and IMU insoles that track gait speed, stride variability and left/right asymmetry every day. A weekly "
              "'steadiness score' goes to the family and, with consent, to a PT, and the voice AI turns trends into gentle nudges.",
         why=[("Before the fall, not after", "Slower gait and variable strides are major fall-risk factors."),
              ("Passive", "Just wear your shoes; charge weekly."),
              ("Feeds reimbursable care", "Gives remote-monitoring and PT programs objective gait data.")],
         ai="Turns data into conversation: 'Your walks are slower; want to book that balance class?'",
         hw="FSR/velostat pressure array, 6-axis IMU, BLE SoC, flex PCB, wireless charging pad.",
         price="$149 / pair", bom="$30–50",
         comp=("FeetMe connected insoles", "Clinical/B2B (no consumer price found)",
               "Connected insoles studied for fall-risk gait parameters in osteoporosis patients.",
               "Consumer-priced and wired into an alert and voice system, not a trial-only tool."),
         non=("iPhone Walking Steadiness", "Free on iPhone",
              "The phone estimates steadiness from walking when it is carried in a pocket.",
              "Needs the phone on the body; seniors often leave it on the counter.")),
    dict(key="air", num="07", name="AIRGUARD", accent=AMBER,
         line="A hip airbag belt that turns a fall into a non-event",
         gap="Gap 6: injury, not just notification",
         what="A slim belt with an IMU that recognizes a fall mid-air and fires twin airbags over the hips before impact. The same event "
              "goes to the Core, which starts a voice check-in. Moonshot: partner or license rather than build first.",
         why=[("Prevents the injury", "Hip fracture, not the fall itself, is what ends independence."),
              ("One ecosystem", "The airbag event joins the same alert and voice flow."),
              ("Clear price gap", "The only known product costs €600+.")],
         ai="After a deployment it confirms the person is okay, logs the event, and asks before alerting family.",
         hw="IMU + fall classifier MCU, cold-gas inflator cartridges, textile airbags, BLE, rechargeable pack.",
         price="$399–499", bom="$120–200",
         comp=("Helite Hip'Air", "€600–650 at launch (~US$720–800)",
               "Wearable hip airbag belt that inflates during a fall.",
               "Cheaper and connected: it triggers voice triage and caregiver alerts."),
         non=("Passive hip-protector pads", "Low-cost garments",
              "Padded underwear that cuts fracture risk but has low adherence and no sensing.",
              "Ours pairs comfort with event data the family can see.")),
]

SOURCES = [
    ("CDC: Older Adult Falls Data", "cdc.gov/falls/data-research"),
    ("National Safety Council: Older adult falls (2023 ED visits, 2024 deaths)", "injuryfacts.nsc.org/home-and-community/safety-topics/older-adult-falls"),
    ("TheSeniorList 2026 Medical Alert Device Usage Report", "theseniorlist.com/research/medical-alert-device-consumer-usage-study"),
    ("Fleming & Brayne, BMJ 2008: inability to get up after falling (90+)", "bmj.com/content/337/bmj.a2227"),
    ("CDC MMWR: bathroom injuries; BMC/PMC bathroom fall injury study", "cdc.gov/mmwr/preview/mmwrhtml/mm6022a1.htm"),
    ("AARP: best medical alert systems 2026 (pricing, fall add-on)", "aarp.org/caregiving/home-care/best-medical-alert-systems"),
    ("SeniorLiving / SafeWise / TechRadar medical alert pricing 2026", "seniorliving.org/medical-alert-systems/mobilehelp"),
    ("NCOA: medical alert systems with no monthly fee", "ncoa.org/adviser/medical-alert-systems/medical-alert-systems-no-monthly-fee"),
    ("Mordor, Meticulous, Fortune BI, TBRC: PERS market sizing", "mordorintelligence.com (medical alert / PERS market report)"),
    ("Axios / NCOA: 3G sunset and PERS devices", "axios.com/2022/02/22/att-3g-sunset-wireless-disrupt-devices"),
    ("Vayyar Care; Calcalist pricing report", "vayyar.com/care"),
    ("Aqara Presence Sensor FP2 (Best Buy listing)", "bestbuy.com/site/6568833.p"),
    ("Nobi smart lamp (Digital Trends, PR Newswire)", "digitaltrends.com/home/nobi-smart-lamp-provides-help-when-older-people-fall"),
    ("Walmart: SkyAngel911 4G no-fee listing; CallToU pagers", "walmart.com/c/kp/fall-detection-device"),
    ("Forbes Health / Smartwatch Insight: no-fee watches", "forbes.com/health/medical-alert-systems/best-medical-alert-watches"),
    ("Starkey: hearing aid fall alerts", "hearingreview.com (Starkey Livio AI fall detection)"),
    ("Helite Hip'Air pricing (New Atlas, EASTIN)", "newatlas.com/helite-hipair-wearable-airbag/52867"),
    ("Epilepsy Action Australia factsheet May 2026; FDA K243199", "epilepsy.org.au · accessdata.fda.gov/cdrh_docs/pdf24/K243199.pdf"),
    ("Empatica EpiMonitor", "empatica.com/epimonitor"),
    ("FeetMe insoles trial NCT05155761; STRIDE insoles arXiv 2612.08467", "clinicaltrials.gov/study/NCT05155761"),
    ("ElliQ pricing; Fortune Aug 2026", "elliq.com/products/membership"),
    ("Alexa Emergency Assist (Tom's Guide, Reviewed)", "tomsguide.com/news/alexa-emergency-assist-what-it-is-how-much-it-costs"),
    ("Medicare/Medicaid PERS coverage (Healthline, NCOA)", "healthline.com/health/medicare/life-alert-cost-covered-by-medicare"),
    ("Local voice stacks: Seeed openvoicestream; Pi 5 voice guides", "github.com/Seeed-Solution/openvoicestream"),
    ("Jetson Orin Nano Super / AI HAT+ 2 (Hailo-10H) pricing", "computingforgeeks.com/edge-llm-jetson-orin-vs-ai-hat-2-vs-hailo-10h"),
    ("Loneliness: U-M National Poll on Healthy Aging; National Academies", "ihpi.umich.edu/national-poll-healthy-aging"),
    ("Voice biomarkers: NIH speech clock; MIDUS voice studies", "nih.gov/news-events/nih-research-matters/speech-based-clock-captures-aging"),
    ("T-Mobile T-Satellite free Text to 911", "t-mobile.com/news/network/t-mobile-text-to-911-available-for-everyone"),
]

# ── pages ───────────────────────────────────────────────────────────────


def cover(c):
    grad_rrect(c, 0, 0, W, H, 0, X("#101C33"), X("#1E2F52"))
    c.saveState()
    for i, r in enumerate((420, 330, 240, 150)):
        c.setStrokeColor(VIOLET); c.setStrokeAlpha(0.10 + i * 0.05); c.setLineWidth(1)
        c.circle(W * 0.72, H * 0.46, r, stroke=1, fill=0)
    c.restoreState()
    glow(c, W * 0.72, H * 0.46, 260, VIOLET, a=0.35)
    # house outline
    hx, hy = W * 0.72, H * 0.30
    c.saveState(); c.setStrokeColor(white); c.setStrokeAlpha(0.85); c.setLineWidth(2.4); c.setLineJoin(1)
    p = c.beginPath(); p.moveTo(hx - 150, hy); p.lineTo(hx - 150, hy + 150); p.lineTo(hx, hy + 250)
    p.lineTo(hx + 150, hy + 150); p.lineTo(hx + 150, hy); p.close(); c.drawPath(p, stroke=1, fill=0)
    c.setStrokeAlpha(0.3); c.setLineWidth(1)
    c.line(hx - 150, hy + 80, hx + 150, hy + 80); c.line(hx, hy, hx, hy + 150)
    c.restoreState()
    device_core(c, hx - 70, hy + 6, 0.52)
    for (nx, ny) in ((hx + 75, hy + 148), (hx - 75, hy + 148), (hx + 75, hy + 78)):
        device_halo(c, nx, ny, 0.55)
        c.saveState(); c.setFillColor(SKY); c.setFillAlpha(0.12)
        c.wedge(nx - 60, ny - 60, nx + 60, ny + 60, 240, 60, stroke=0, fill=1); c.restoreState()
    person_stand(c, hx + 60, hy + 2, 0.62, body=X("#E58F65"))
    circ(c, hx + 60, hy + 41, 3.2, fill=RED)
    bubble(c, hx + 14, hy + 196, 150, "Good morning, Margaret. Sleep okay?", fill=VIOLET, ink=white, tail="bl", size=8.4)
    circ(c, M + 8, H - 52, 9, fill=RED); heart(c, M + 8, H - 52.5, 9, white)
    txt(c, M + 24, H - 56, "ECHOSTEP", "AvBold", 12, white, cs=2.4)
    label(c, M, H - 150, "Competitive research · market gaps · hardware concepts", X("#B9A8FF"), 8)
    txt(c, M, H - 196, "Beyond the", "AvBold", 46, white)
    txt(c, M, H - 246, "$50 button.", "AvBold", 46, white)
    para(c, M, H - 282, "Where the medical-alert market is failing older adults, and seven hardware concepts, built around a "
         "private on-device AI voice, that a $50 Amazon pendant cannot copy.", "AvReg", 12.5, X("#C9D3E6"), 330, 18)
    y = 120
    for k, v in (("Searches & sources", "28 cited sources, Dec 2026"), ("Concepts", "7 devices · 1 local AI platform"),
                 ("Recommendation", "EchoStep Home: Core + Halo + Charm")):
        label(c, M, y, k, X("#8EA0C2"), 6.8)
        txt(c, M, y - 15, v, "AvDemi", 10.5, white)
        y -= 36


def market_page(c, n):
    page_bg(c, n, "Market reality")
    title(c, "01 · The market", "Big, growing, and still built around a button",
          "Adoption is tiny, the people who own a device mostly do not wear it, and the cheap tier is a race to the bottom.")
    tiles = [
        ("14M+", "adults 65+ report a fall each year; about 37% need medical treatment", "CDC", RED),
        ("43,020", "fall deaths among adults 65+ in 2024; 3.85M ED visits in 2023", "NSC / NCHS", RED),
        ("9%", "medical-alert adoption; only 18% of owners wear it at all times", "TheSeniorList 2026 survey", VIOLET),
        ("30%", "of fallers aged 90+ had lain on the floor for 1 hour or more; 80% could not get up", "BMJ 2008", AMBER),
        ("$25–60", "per month for monitored PERS in 2026; fall detection is usually about +$10/mo", "AARP · SeniorLiving", SKY),
        ("$6–10B", "global PERS market in 2026, ~6–7% CAGR (range across 8 analyst reports)", "Mordor · Meticulous · TBRC", TEAL),
    ]
    tw, th = (W - 2 * M - 2 * 14 - 230) / 3, 128
    for i, (big, s, src, col) in enumerate(tiles):
        tx = M + (i % 3) * (tw + 14)
        ty = H - 196 - (i // 3) * (th + 14) - th + 60
        shadow(c, tx, ty, tw, th, 14, a=0.015)
        rrect(c, tx, ty, tw, th, 14, fill=PANEL)
        rrect(c, tx, ty + th - 5, tw, 5, 2.5, fill=col)
        txt(c, tx + 16, ty + th - 46, big, "AvBold", 30, INK)
        para(c, tx + 16, ty + th - 66, s, "AvReg", 8.6, MUTED, tw - 30, 11.6)
        txt(c, tx + 16, ty + 12, src, "AvDemi", 6.6, col)
    # sidebar: the $50 tier
    sx, sw = W - M - 220, 220
    sy, sh = 52, H - 196 + 60 - 52
    rrect(c, sx, sy, sw, sh, 16, fill=INK)
    label(c, sx + 18, sy + sh - 26, "What the $50 Amazon tier really is", X("#FFB3B5"), 7)
    pts = [("Price", "$20–110 'no subscription' SOS pendants and watches; CallToU-style pagers $24–41."),
           ("Who answers", "Family or a pager receiver. No 24/7 center, so it depends on someone picking up."),
           ("Evidence", "NCOA reviewers could not find reliable fall detection without a monthly fee; few independent tests exist."),
           ("Failure mode", "Cellular units die silently: ~2M devices, including hundreds of thousands of PERS, were stranded by the 3G sunset."),
           ("So", "Do not fight on BOM. Fight on outcome: nothing to wear, it talks back, and it proves it works every day.")]
    y = sy + sh - 52
    for k, v in pts:
        txt(c, sx + 18, y, k.upper(), "AvDemi", 6.8, X("#9FB3D8"), cs=1)
        y = para(c, sx + 18, y - 13, v, "AvReg", 8.4, white, sw - 36, 11.4) - 9


def landscape_page(c, n):
    page_bg(c, n, "Competitive landscape")
    title(c, "02 · Competitor map", "Everyone crowds the bottom-left. The top-right is empty.",
          "Plotted by form factor (worn vs ambient) and timing (after the fall vs before it). Violet ring = conversational AI.")
    gx, gy, gw, gh = M + 40, 60, 520, 400
    rrect(c, gx, gy, gw, gh, 14, fill=PANEL)
    rrect(c, gx + gw / 2, gy + gh / 2, gw / 2, gh / 2, 14, fill=VIOLET, alpha=0.07)
    c.saveState(); c.setStrokeColor(VIOLET); c.setDash(4, 3); c.setLineWidth(1.2)
    c.roundRect(gx + gw / 2 + 8, gy + gh / 2 + 8, gw / 2 - 16, gh / 2 - 16, 10, stroke=1, fill=0); c.restoreState()
    txt(c, gx + gw * 0.75, gy + gh - 34, "WHITE SPACE", "AvBold", 9, VIOLET, "c", cs=2)
    txt(c, gx + gw * 0.75, gy + gh - 48, "ambient + predictive + local voice AI", "AvMed", 8, VIOLET, "c")
    c.setStrokeColor(RULE); c.setLineWidth(0.8)
    c.line(gx + gw / 2, gy + 10, gx + gw / 2, gy + gh - 10); c.line(gx + 10, gy + gh / 2, gx + gw - 10, gy + gh / 2)
    txt(c, gx + 12, gy - 14, "DETECTS AFTER THE FALL", "AvDemi", 7.4, MUTED)
    txt(c, gx + gw - 12, gy - 14, "PREDICTS & PREVENTS", "AvDemi", 7.4, MUTED, "r")
    c.saveState(); c.translate(gx - 14, gy + gh / 2); c.rotate(90)
    txt(c, -gh / 2 + 10, 0, "MUST BE WORN & REMEMBERED", "AvDemi", 7.4, MUTED)
    txt(c, gh / 2 - 10, 0, "NOTHING TO WEAR", "AvDemi", 7.4, MUTED, "r")
    c.restoreState()
    pts = [("Amazon $20–60 SOS pendants", 0.07, 0.09, RED, False, "r"), ("SkyAngel911FD", 0.13, 0.19, RED, False, "r"),
           ("Medical Guardian · Bay Alarm · MobileHelp", 0.17, 0.31, RED, False, "r"), ("Apple Watch", 0.33, 0.13, SKY, False, "r"),
           ("Starkey hearing aids", 0.26, 0.40, SKY, False, "r"), ("NightWatch · Empatica", 0.24, 0.24, AMBER, False, "r"),
           ("Helite Hip'Air", 0.43, 0.07, AMBER, False, "r"), ("FeetMe insoles", 0.74, 0.15, TEAL, False, "l"),
           ("iPhone Walking Steadiness", 0.66, 0.28, TEAL, False, "l"),
           ("Alexa Emergency Assist", 0.08, 0.86, SKY, True, "r"), ("Aqara FP2", 0.16, 0.73, SKY, False, "r"),
           ("Vayyar Care", 0.30, 0.90, SKY, False, "r"), ("Nobi smart lamp", 0.42, 0.78, SKY, False, "r"),
           ("ElliQ (companion)", 0.40, 0.62, VIOLET, True, "r")]
    for name, fx, fy, col, ai, side in pts:
        px, py = gx + fx * gw, gy + fy * gh
        if ai:
            circ(c, px, py, 9, stroke=VIOLET, lw=1.6)
        circ(c, px, py, 5, fill=col)
        txt(c, px + (9 if side == "r" else -9), py - 3, name, "AvMed", 7.4, INK, "l" if side == "r" else "r")
    lx, ly = gx + 0.80 * gw, gy + 0.80 * gh - 20
    glow(c, lx, ly, 30, VIOLET, a=0.5)
    circ(c, lx, ly, 8, fill=VIOLET); heart(c, lx, ly - 0.5, 8, white)
    txt(c, lx, ly - 22, "EchoStep Home", "AvBold", 9, INK, "c")
    # legend / read-out
    rx, rw = gx + gw + 30, W - M - (gx + gw + 30)
    label(c, rx, H - 168, "How to read it", RED)
    y = H - 186
    for col, s in ((RED, "Classic PERS and the cheap Amazon tier: worn, reactive, button-first."),
                   (SKY, "Ambient sensing: radar, lamps, smart speakers. Mostly B2B or not medical-grade."),
                   (AMBER, "Specialist wearables: seizure monitors and hip airbags. Expensive or Rx."),
                   (TEAL, "Prevention: gait analytics. Clinical or phone-bound, no alert chain."),
                   (VIOLET, "Conversational AI: ElliQ and Alexa. Cloud-based; neither detects a fall.")):
        circ(c, rx + 5, y + 3, 4.5, fill=col)
        y = para(c, rx + 16, y, s, "AvReg", 8.6, INK, rw - 16, 11.6) - 8
    rrect(c, rx, 60, rw, 132, 12, fill=INK)
    label(c, rx + 14, 172, "The opening", X("#B9A8FF"))
    para(c, rx + 14, 154, "No product combines ambient detection, prevention signals and a voice that talks the person through "
         "an emergency, privately and without a required subscription. That combination is the moat.", "AvMed", 9, white, rw - 28, 12.6)


GAPS = [
    ("1", "Nobody wears it", "Adoption is 9%, and only 18% of owners wear the device at all times. Detection has to work with nothing worn.", RED),
    ("2", "The long lie", "80% of fallers aged 90+ could not get up and 30% lay there 1 hour or more. A long lie means more hospital stays and higher mortality.", RED),
    ("3", "The bathroom blind spot", "Bathroom falls are twice as likely to injure as living-room ones, and wearables come off in the shower.", TEAL),
    ("4", "Silent failure", "The 3G sunset stranded ~2M alarm devices. Most units never prove they still work until the day they are needed.", AMBER),
    ("5", "Subscription fatigue", "$25–60/mo plus ~$10 for fall detection; 23% of non-users cite cost. Local AI removes the per-minute cloud bill.", SKY),
    ("6", "Detect, never prevent", "Nearly every product acts after impact. Gait speed, stride variability and voice changes are early risk signals.", TEAL),
    ("7", "Lonely and unheard", "37% of adults 50–80 feel lonely. Isolation carries mortality risk compared to smoking. ElliQ charges $50–60/mo and runs in the cloud.", VIOLET),
    ("8", "$50 copycats", "Amazon pendants alert family only and are rarely tested. Their weakness is trust and outcomes, not price.", RED),
]


def gaps_page(c, n):
    page_bg(c, n, "Market gaps")
    title(c, "03 · Real gaps", "Eight gaps the current market leaves open",
          "Each gap is backed by a cited data point. The concepts that follow map one-to-one onto these.")
    cw, ch = (W - 2 * M - 3 * 12) / 4, 186
    answers = ["HALO · CHARM", "HALO · CORE", "TIDE", "CORE (daily self-test)", "CORE (local AI)", "STRIDE · NIGHTLINE · AIRGUARD", "CORE", "CHARM"]
    for i, (num, head, body, col) in enumerate(GAPS):
        x = M + (i % 4) * (cw + 12)
        y = H - 140 - (i // 4 + 1) * (ch + 12) + 12
        shadow(c, x, y, cw, ch, 14, a=0.015)
        rrect(c, x, y, cw, ch, 14, fill=PANEL)
        circ(c, x + 26, y + ch - 28, 14, fill=col, alpha=0.14)
        txt(c, x + 26, y + ch - 33, num, "AvBold", 13, col, "c")
        txt(c, x + 46, y + ch - 32, head, "AvBold", 10.2, INK)
        para(c, x + 16, y + ch - 62, body, "AvReg", 8.8, MUTED, cw - 32, 12.4)
        c.setStrokeColor(RULE); c.setLineWidth(0.6); c.line(x + 16, y + 40, x + cw - 16, y + 40)
        txt(c, x + 16, y + 26, "ANSWERED BY", "AvDemi", 6.2, MUTED, cs=1)
        txt(c, x + 16, y + 13, answers[i], "AvBold", 8.4, col)


def ai_page(c, n):
    page_bg(c, n, "The distinction")
    title(c, "04 · The unfair advantage", "An AI voice that talks you through it, running in the home",
          "Not a chatbot bolted on. The voice is the safety layer: it confirms, triages, reassures and escalates, and it keeps people company the other 364 days.")
    # pipeline
    px, py, pw, ph = M, 240, W - 2 * M, 222
    rrect(c, px, py, pw, ph, 16, fill=PANEL)
    label(c, px + 16, py + ph - 22, "Streaming pipeline · on-device", VIOLET)
    boxes = [("Mic array", "4 mics, beamforming,\necho cancel", SKY), ("VAD + wake", "Silero-class VAD,\nbarge-in", SKY),
             ("Streaming ASR", "sherpa-onnx · Moonshine\n· Vosk (partials)", VIOLET), ("Small LLM", "1–4B quantized + home\nmemory & persona", VIOLET),
             ("Streaming TTS", "Piper · Kokoro-class,\nslow, warm voice", VIOLET), ("Speaker", "Room node nearest\nthe person", SKY)]
    bw, gap = (pw - 32 - 5 * 18) / 6, 18
    for i, (h1, h2, col) in enumerate(boxes):
        bx = px + 16 + i * (bw + gap)
        by = py + 70
        rrect(c, bx, by, bw, 66, 10, fill=col, alpha=0.1)
        rrect(c, bx, by + 62, bw, 4, 2, fill=col)
        txt(c, bx + 10, by + 44, h1, "AvBold", 9.4, INK)
        yy = by + 30
        for ln in h2.split("\n"):
            txt(c, bx + 10, yy, ln, "AvReg", 7.4, MUTED)
            yy -= 10
        if i < 5:
            ax = bx + bw + 3
            c.saveState(); c.setStrokeColor(MUTED); c.setLineWidth(1.1)
            c.line(ax, by + 33, ax + gap - 6, by + 33)
            p = c.beginPath(); p.moveTo(ax + gap - 6, by + 36.5); p.lineTo(ax + gap - 2, by + 33); p.lineTo(ax + gap - 6, by + 29.5); p.close()
            c.setFillColor(MUTED); c.drawPath(p, stroke=0, fill=1); c.restoreState()
    # safety engine
    sx = px + 16 + 2 * (bw + gap)
    sw = 2 * bw + gap
    rrect(c, sx, py + 158, sw, 30, 10, fill=RED)
    txt(c, sx + sw / 2, py + 169, "Deterministic safety engine: radar · IMU · button · keywords", "AvDemi", 7.8, white, "c")
    c.saveState(); c.setStrokeColor(RED); c.setDash(3, 2); c.setLineWidth(1)
    c.line(sx + sw / 2, py + 158, sx + sw / 2, py + 136); c.restoreState()
    para(c, px + 16, py + 46, "Rule: the LLM never decides alone whether to call for help. Sensor events and keywords ('help', "
         "'can't get up', silence) escalate deterministically; the LLM only shapes what is said while that happens.",
         "AvMed", 8.6, INK, pw - 32, 11.8)
    para(c, px + 16, py + 20, "Examples, not final picks: sherpa-onnx, Vosk and Picovoice are cited 2026 streaming ASR options; Piper is the common local TTS.",
         "AvReg", 7.4, MUTED, pw - 32, 10)
    # latency budget + hardware
    lx, lw = M, 330
    rrect(c, lx, 52, lw, 170, 14, fill=PANEL)
    label(c, lx + 16, 202, "Latency budget (target, not yet measured)", VIOLET)
    segs = [("End of speech", 200, SKY), ("ASR final", 150, VIOLET), ("LLM 1st token", 250, X("#9B82FF")),
            ("TTS 1st audio", 150, X("#B9A8FF")), ("Playback", 100, SKY)]
    total = sum(s[1] for s in segs)
    bx, bwid = lx + 16, lw - 32
    for name, ms, col in segs:
        sw2 = bwid * ms / total
        rrect(c, bx, 160, sw2 - 2, 22, 4, fill=col)
        txt(c, bx + 4, 146, f"{ms} ms", "AvDemi", 7, INK)
        txt(c, bx + 4, 136, name, "AvReg", 6.4, MUTED)
        bx += sw2
    txt(c, lx + 16, 112, f"~{total} ms mouth-to-ear", "AvBold", 14, INK)
    para(c, lx + 16, 96, "For reference, Seeed reports 58 ms end-of-speech to first audio on a Jetson Orin NX (vendor demo). "
         "CPU-only Pi 5 builds report 5–25 s per reply, which is too slow for natural talk.", "AvReg", 7.8, MUTED, lw - 32, 10.6)
    hx = lx + lw + 14
    hw = W - M - hx
    rrect(c, hx, 52, hw, 170, 14, fill=PANEL)
    label(c, hx + 16, 202, "Where it runs: hardware options", VIOLET)
    rows = [("Pi 5 CPU only", "~$80", "Cheap; seconds of lag. Fine for reminders, not for conversation."),
            ("Pi 5 + AI HAT+ 2 (Hailo-10H)", "$130, now ~$200", "8 GB on the accelerator; small LLMs must be compiled; some tests show CPU decodes faster."),
            ("Jetson Orin Nano Super", "$249 (reported $399 since Jul 2026)", "Best model zoo and speed today. Use it as the Core dev platform."),
            ("Custom SoM with NPU (RK3588-class)", "volume pricing", "Production path; Seeed's stack fits in 3.2–4.4 GB on RK.")]
    y = 182
    for k, p_, d in rows:
        txt(c, hx + 16, y, k, "AvDemi", 8.6, INK)
        txt(c, hx + hw - 16, y, p_, "AvDemi", 8, VIOLET, "r")
        y = para(c, hx + 16, y - 11, d, "AvReg", 7.6, MUTED, hw - 32, 10) - 7


def story_page(c, n):
    page_bg(c, n, "How it feels")
    title(c, "05 · A fall, minute by minute", "What a $50 pendant cannot do",
          "Same afternoon, two outcomes. Top: today's Amazon pendant, if it is being worn at all. Bottom: EchoStep Home with nothing worn.")
    y0 = H - 150
    rrect(c, M, y0 - 50, W - 2 * M, 44, 12, fill=PANEL)
    rrect(c, M, y0 - 50, 5, 44, 2.5, fill=RED)
    label(c, M + 16, y0 - 24, "Today: $50 pendant", RED)
    label(c, M, 364, "With EchoStep Home: nothing worn", VIOLET)
    steps = ["2:14  Falls in the living room; the pendant is on the nightstand.", "2:14–5:40  Long lie. No alert is ever sent.",
             "5:40  Daughter calls; no answer. Drives over.", "6:30  Found on the floor; ambulance; hospital stay."]
    sw = (W - 2 * M - 140) / 4
    for i, s in enumerate(steps):
        para(c, M + 130 + i * sw, y0 - 24, s, "AvReg", 8, INK, sw - 14, 10.6)
    frames = [
        ("2:14:03", "Radar sees the fall", "Halo flags a fall in the living room. No wearable involved; posture is a point cloud, not video.", SKY),
        ("2:14:06", "Voice reaches her first", "'Margaret, I saw you go down. Are you hurt?' She says her hip hurts and she can't get up.", VIOLET),
        ("2:14:09", "Deterministic escalation", "Pain + 'can't get up' meets the rule: call Sarah. No answer in 60 s, so the 24/7 center is called (optional plan).", RED),
        ("2:15–2:30", "Never alone on the floor", "'Sarah is 8 minutes away. There's a blanket on the sofa to your left.' The door code is sent to the responders.", TEAL),
    ]
    fw = (W - 2 * M - 3 * 12) / 4
    fy, fh = 52, 300
    for i, (t, h1, body, col) in enumerate(frames):
        fx = M + i * (fw + 12)
        shadow(c, fx, fy, fw, fh, 14, a=0.015)
        rrect(c, fx, fy, fw, fh, 14, fill=PANEL)
        ix, iy, iw, ih = fx + 10, fy + fh - 150, fw - 20, 140
        grad_rrect(c, ix, iy, iw, ih, 10, X("#E8EFF8"), X("#F7F4EE"))
        rrect(c, ix, iy, iw, 26, 10, fill=X("#E6DCCB"))
        if i == 0:
            nx = ix + iw / 2
            c.saveState(); c.setFillColor(SKY); c.setFillAlpha(0.12)
            c.wedge(nx - 120, iy + ih - 120, nx + 120, iy + ih + 120, 240, 60, stroke=0, fill=1); c.restoreState()
            device_halo(c, nx, iy + ih - 4, 0.6)
            person_lying(c, ix + 40, iy + 22, 0.8)
        elif i == 1:
            person_lying(c, ix + 40, iy + 22, 0.8)
            bubble(c, ix + 10, iy + ih - 58, iw - 20, "Are you hurt?", fill=VIOLET, ink=white, tail="bl", size=8)
            waves(c, ix + iw - 20, iy + ih - 16, VIOLET, start=200, ext=70)
        elif i == 2:
            notif(c, ix + 10, iy + 54, iw - 20, "Fall · hip pain", "Calling Sarah… then 24/7 center.")
            person_lying(c, ix + 40, iy + 22, 0.8)
        else:
            person_lying(c, ix + 40, iy + 22, 0.8)
            rrect(c, ix + 72, iy + 20, 52, 18, 8, fill=AMBER, alpha=0.9)
            bubble(c, ix + 10, iy + ih - 58, iw - 20, "Sarah is 8 minutes away.", fill=VIOLET, ink=white, tail="bl", size=8)
        txt(c, fx + 14, fy + fh - 172, t, "MonoB", 8.4, col)
        txt(c, fx + 14, fy + fh - 190, h1, "AvBold", 11, INK)
        para(c, fx + 14, fy + fh - 208, body, "AvReg", 8.4, MUTED, fw - 28, 11.6)


def concept_page(c, n, d):
    page_bg(c, n, f"Concept {d['num']}")
    acc = d["accent"]
    txt(c, M, H - 92, d["num"], "AvBold", 40, acc)
    txt(c, M + 66, H - 72, d["name"], "AvBold", 24, INK, cs=2)
    txt(c, M + 66, H - 90, d["line"], "AvMed", 11, MUTED)
    gw = pdfmetrics.stringWidth(d["gap"], "AvDemi", 7.2) + 14
    chip(c, W - M - gw, H - 82, d["gap"], acc)
    # illustration
    ix, iy, iw, ih = M, 172, 404, H - 112 - 172
    ILLS[d["key"]](c, ix, iy, iw, ih)
    # right column
    rx, rw = ix + iw + 22, W - M - (ix + iw + 22)
    y = H - 122
    label(c, rx, y, "What it is", acc)
    y = para(c, rx, y - 14, d["what"], "AvReg", 8.7, INK, rw, 11.8) - 8
    label(c, rx, y, "Why it is different", acc)
    y -= 15
    for h1, body in d["why"]:
        rrect(c, rx, y - 1, 6, 6, 1.5, fill=acc)
        txt(c, rx + 12, y, h1, "AvDemi", 8.7, INK)
        y = para(c, rx + 12, y - 11, body, "AvReg", 8.1, MUTED, rw - 12, 10.6) - 5
    y -= 2
    lines = simpleSplit(d["ai"], "AvReg", 8.1, rw - 24)
    bh = 24 + len(lines) * 10.6
    rrect(c, rx, y - bh + 8, rw, bh, 10, fill=VIOLET, alpha=0.09)
    label(c, rx + 12, y - 6, "AI voice role", VIOLET, 6.8)
    para(c, rx + 12, y - 18, d["ai"], "AvReg", 8.1, INK, rw - 24, 10.6)
    y -= bh + 6
    label(c, rx, y, "Core hardware", acc)
    y = para(c, rx, y - 13, d["hw"], "AvReg", 8.1, MUTED, rw, 10.6) - 6
    # price tiles
    tw = (rw - 10) / 2
    for i, (k, v) in enumerate((("Target retail", d["price"]), ("Est. BOM @1k units", d["bom"]))):
        tx = rx + i * (tw + 10)
        rrect(c, tx, 176, tw, 40, 10, fill=PANEL)
        txt(c, tx + 12, 202, k.upper(), "AvDemi", 6.4, MUTED, cs=1)
        txt(c, tx + 12, 184, v, "AvBold", 13, INK if i else acc)
    # competitor cards
    cw = (W - 2 * M - 14) / 2
    for i, (kind, data, col) in enumerate((("Closest competitor", d["comp"], RED), ("Closest non-competitor", d["non"], SKY))):
        cx = M + i * (cw + 14)
        shadow(c, cx, 40, cw, 118, 14, a=0.015)
        rrect(c, cx, 40, cw, 118, 14, fill=PANEL)
        rrect(c, cx, 40, 5, 118, 2.5, fill=col)
        label(c, cx + 18, 140, kind, col)
        name, price, what, edge = data
        txt(c, cx + 18, 122, name, "AvBold", 11.5, INK)
        txt(c, cx + cw - 16, 122, price, "AvDemi", 8, col, "r") if pdfmetrics.stringWidth(name, "AvBold", 11.5) + pdfmetrics.stringWidth(price, "AvDemi", 8) < cw - 50 else None
        yy = 108
        if pdfmetrics.stringWidth(name, "AvBold", 11.5) + pdfmetrics.stringWidth(price, "AvDemi", 8) >= cw - 50:
            txt(c, cx + 18, yy, price, "AvDemi", 8, col)
            yy -= 13
        yy = para(c, cx + 18, yy, what, "AvReg", 8.3, MUTED, cw - 36, 11) - 4
        txt(c, cx + 18, yy, "OUR EDGE", "AvDemi", 6.6, col, cs=1)
        para(c, cx + 70, yy, edge, "AvMed", 8.3, INK, cw - 88, 11)


def system_page(c, n):
    page_bg(c, n, "System")
    title(c, "06 · How it fits together", "One brain, cheap ears everywhere",
          "The Core runs the AI once per home. Every other device is a low-cost sensor with a speaker, so adding a room costs $79, not another subscription.")
    fx, fy, fw, fh = M, 52, 470, 430
    rrect(c, fx, fy, fw, fh, 16, fill=PANEL)
    rooms = [("Bedroom", fx + 16, fy + 200, 210, 214, "night"), ("Bath", fx + 236, fy + 260, 100, 154, "tide"),
             ("Hall", fx + 236, fy + 200, 100, 52, None), ("Living room", fx + 16, fy + 16, 320, 176, "core"),
             ("Kitchen", fx + 346, fy + 16, 108, 398, "halo")]
    for name, x, y, w, h, kind in rooms:
        rrect(c, x, y, w, h, 8, fill=X("#F4F1EA"), stroke=RULE, lw=1.2)
        txt(c, x + 10, y + h - 16, name.upper(), "AvDemi", 6.8, MUTED, cs=1)
    core = (fx + 110, fy + 90)
    nodes = [(fx + 120, fy + 320, "Nightline", AMBER), (fx + 286, fy + 340, "Tide", TEAL), (fx + 400, fy + 220, "Halo", SKY),
             (fx + 250, fy + 150, "Halo", SKY), (fx + 286, fy + 226, "Halo", SKY)]
    c.saveState(); c.setStrokeColor(VIOLET); c.setDash(3, 3); c.setLineWidth(1); c.setStrokeAlpha(0.6)
    for x, y, _, _ in nodes:
        c.line(core[0], core[1], x, y)
    c.line(core[0], core[1], fx + 210, fy + 60)
    c.restoreState()
    for x, y, nm, col in nodes:
        glow(c, x, y, 26, col, a=0.4)
        circ(c, x, y, 8, fill=PANEL, stroke=col, lw=2.4)
        txt(c, x, y - 20, nm, "AvDemi", 7.2, INK, "c")
    device_core(c, core[0], core[1] - 30, 0.42)
    txt(c, core[0], core[1] - 44, "Core", "AvBold", 8, INK, "c")
    person_stand(c, fx + 210, fy + 34, 0.42, body=X("#E58F65"))
    circ(c, fx + 210, fy + 60, 2.6, fill=RED)
    txt(c, fx + 230, fy + 50, "Charm", "AvDemi", 7.2, INK)
    # right: escalation chain
    rx, rw = fx + fw + 20, W - M - (fx + fw + 20)
    label(c, rx, H - 150, "Escalation chain", RED)
    chain = [("1 · Talk", "Voice check-in in the room where the event happened.", VIOLET),
             ("2 · Family", "Push, then auto-call through the iOS app (already built); shows who acknowledged.", SKY),
             ("3 · 24/7 center", "Optional paid plan, partnered with an existing UL-listed central station.", RED),
             ("4 · Responders", "Location, door code, meds list and a summary of what the person said.", TEAL)]
    y = H - 172
    for h1, body, col in chain:
        rrect(c, rx, y - 30, rw, 40, 10, fill=col, alpha=0.08)
        rrect(c, rx, y - 30, 4, 40, 2, fill=col)
        txt(c, rx + 14, y - 2, h1, "AvBold", 9.4, INK)
        para(c, rx + 14, y - 14, body, "AvReg", 7.8, MUTED, rw - 24, 10)
        y -= 48
    label(c, rx, y - 4, "Never-silent connectivity", AMBER)
    y = para(c, rx, y - 18, "Wi-Fi first, LTE-M fallback in the Core, 8-hour battery. Every device checks in daily, and the family app shows "
             "'last verified' for each one. That directly answers the 3G-sunset silent-failure problem.", "AvReg", 8.4, INK, rw, 11.4) - 8
    label(c, rx, y, "Satellite (watch item)", MUTED)
    para(c, rx, y - 14, "T-Mobile made satellite Text-to-911 free for compatible phones in Nov 2025. Track direct-to-cell for future rural fallback.",
         "AvReg", 8, MUTED, rw, 10.8)


def matrix_page(c, n):
    page_bg(c, n, "Compare")
    title(c, "07 · Concept scorecard", "What to build first",
          "Scores are our judgment (1–5) from the research. Prototype time assumes this repo: ESP32 firmware, Pi device code, FastAPI relay and iOS app.")
    cols = ["Concept", "Gap", "Retail", "Est. BOM", "Uniqueness", "Moat", "Build ease", "Reg. risk", "Proto"]
    widths = [110, 130, 70, 70, 76, 66, 76, 70, 60]
    total = sum(widths)
    widths = [w_ * (W - 2 * M) / total for w_ in widths]
    rows = [("01 Core", "Lonely / cloud AI", "$249", "$110–160", 5, 5, 3, "Low", "4 wk"),
            ("02 Halo", "Not worn; long lie", "$79", "$25–40", 4, 4, 4, "Low", "3 wk"),
            ("03 Tide", "Bathroom", "$99", "$35–50", 4, 3, 3, "Low", "6 wk"),
            ("04 Charm", "$50 copycats", "$49", "$8–14", 2, 2, 5, "Low", "2 wk"),
            ("05 Nightline", "Night / seizure", "$129", "$30–45", 4, 3, 3, "Med–High", "8 wk"),
            ("06 Stride", "Prevention", "$149", "$30–50", 4, 4, 2, "Med", "12 wk"),
            ("07 Airguard", "Injury", "$399–499", "$120–200", 5, 4, 1, "High", "Partner")]
    accents = [d["accent"] for d in CONCEPTS]
    ty = H - 150
    rrect(c, M, 56, W - 2 * M, ty - 56 + 14, 14, fill=PANEL)
    x = M + 14
    for col_, w_ in zip(cols, widths):
        label(c, x, ty - 10, col_, MUTED, 6.8)
        x += w_
    rh = 52
    for r, row in enumerate(rows):
        y = ty - 30 - r * rh
        if r % 2 == 0:
            rrect(c, M + 6, y - rh + 18, W - 2 * M - 12, rh, 8, fill=BG)
        x = M + 14
        for j, (v, w_) in enumerate(zip(row, widths)):
            yy = y - 6
            if j == 0:
                circ(c, x + 4, yy + 3, 4, fill=accents[r])
                txt(c, x + 14, yy, v, "AvBold", 9.6, INK)
            elif isinstance(v, int):
                for k in range(5):
                    circ(c, x + 4 + k * 10, yy + 3, 3.4, fill=accents[r] if k < v else RULE)
            else:
                txt(c, x, yy, v, "AvMed" if j > 1 else "AvReg", 8.8, INK)
            x += w_


def rec_page(c, n):
    page_bg(c, n, "Recommendation")
    title(c, "08 · Recommendation", "Ship 'EchoStep Home': Core + 2 Halo + Charm",
          "Lead with the AI voice and ambient detection. Use Charm only to meet Amazon on price at the door, not to compete with it.")
    cw = (W - 2 * M - 2 * 14) / 3
    cards = [
        ("Positioning", VIOLET, [
            "'The home that notices, and talks back, privately.'",
            "Not a medical-alert button: a safety companion. Nothing to wear, nothing to remember.",
            "Proof point for families: every device is verified daily in the app."]),
        ("Pricing model (proposal)", RED, [
            "Kit $399 (Core $249 + 2 Halo + Charm); add rooms at $79.",
            "Family alerts and voice: $0/mo, made possible by local AI.",
            "Optional 24/7 central-station plan ~$14.99/mo, below the $25–60 market.",
            "Later: Medicare Advantage and Medicaid HCBS channels (coverage varies by plan and state)."]),
        ("How we beat the $50 tier", TEAL, [
            "Do not match their BOM; make the comparison about outcomes: who answers, how fast, and whether it works.",
            "Lead demos with the long-lie story: their pendant on the nightstand vs our radar + voice.",
            "Put Charm on Amazon at $49 as the funnel into the system."]),
    ]
    for i, (h1, col, items) in enumerate(cards):
        x = M + i * (cw + 14)
        y0, hh = 250, H - 150 - 250 + 20
        shadow(c, x, y0, cw, hh, 14, a=0.015)
        rrect(c, x, y0, cw, hh, 14, fill=PANEL)
        rrect(c, x, y0 + hh - 5, cw, 5, 2.5, fill=col)
        txt(c, x + 16, y0 + hh - 30, h1, "AvBold", 12, INK)
        y = y0 + hh - 52
        for it in items:
            circ(c, x + 19, y + 3, 2.4, fill=col)
            y = para(c, x + 28, y, it, "AvReg", 8.8, INK, cw - 44, 12) - 7
    # roadmap
    rrect(c, M, 52, W - 2 * M - 250, 184, 14, fill=INK)
    label(c, M + 18, 214, "Roadmap", X("#B9A8FF"))
    phases = [("0–30 days", "Voice demo on Jetson: streaming ASR, small LLM and TTS with barge-in. Halo v0 = ESP32-S3 + 60 GHz radar module."),
              ("30–90 days", "Deterministic safety engine, 10 home pilots, false-alarm and missed-fall logging, iOS app escalation."),
              ("90–180 days", "Tide + Nightline. Industrial design for Core and Charm. Central-station partner. FCC prep."),
              ("Later", "Stride with a PT partner; license or co-build Airguard; explore FDA pathway for seizure claims.")]
    pw = (W - 2 * M - 250 - 36) / 4
    for i, (k, v) in enumerate(phases):
        x = M + 18 + i * pw
        circ(c, x + 5, 186, 5, fill=VIOLET)
        if i < 3:
            c.setStrokeColor(X("#3A4A6A")); c.setLineWidth(1.2); c.line(x + 12, 186, x + pw - 2, 186)
        txt(c, x, 166, k, "AvBold", 9.6, white)
        para(c, x, 150, v, "AvReg", 8, X("#C9D3E6"), pw - 14, 10.8)
    rx = W - M - 236
    rrect(c, rx, 52, 236, 184, 14, fill=PANEL)
    label(c, rx + 16, 214, "Key risks & mitigations", RED)
    risks = [("False alarms", "voice confirm before escalating"), ("AI says something wrong", "safety engine is rule-based, LLM is only the voice"),
             ("Medical claims", "launch as wellness; seizure claims need FDA (NightWatch+ US is Rx)"),
             ("Older-adult speech", "tune ASR on elderly speech; yes/no fallbacks")]
    y = 196
    for k, v in risks:
        txt(c, rx + 16, y, k, "AvDemi", 8.4, INK)
        y = para(c, rx + 16, y - 11, v, "AvReg", 7.8, MUTED, 204, 10.2) - 6


def sources_page(c, n):
    page_bg(c, n, "Sources")
    title(c, "09 · Sources", "Where the numbers come from",
          "Several pricing sources are affiliate review sites; treat them as indicative and confirm before external use.")
    half = (len(SOURCES) + 1) // 2
    cw = (W - 2 * M - 20) / 2
    for col in range(2):
        y = H - 140
        for i, (t, u) in enumerate(SOURCES[col * half:(col + 1) * half]):
            num = col * half + i + 1
            txt(c, M + col * (cw + 20), y, f"{num:02d}", "MonoB", 7.4, RED)
            txt(c, M + col * (cw + 20) + 20, y, t, "AvDemi", 8, INK)
            txt(c, M + col * (cw + 20) + 20, y - 11, u, "Mono", 6.6, MUTED)
            y -= 29


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("EchoStep: Market Gaps & Hardware Concepts")
    c.setAuthor("EchoStep")
    cover(c); c.showPage()
    n = 2
    for fn in (market_page, landscape_page, gaps_page, ai_page, story_page):
        fn(c, n); c.showPage(); n += 1
    for d in CONCEPTS:
        concept_page(c, n, d); c.showPage(); n += 1
    for fn in (system_page, matrix_page, rec_page, sources_page):
        fn(c, n); c.showPage(); n += 1
    c.save()
    print(f"wrote {OUT} ({n - 1} pages)")


if __name__ == "__main__":
    main()

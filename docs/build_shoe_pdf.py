"""Build docs/Lifeline-EchoStep-Shoe-Concept.pdf: a shoe-mounted ultrasonic (HC-SR04) + IMU concept
that turns every step into a sonar sweep and builds a 3D map of the home, lidar-style.

Run: python3 docs/build_shoe_pdf.py   (reuses drawing helpers from build_market_pdf.py)
"""
import math
import random
from pathlib import Path

from reportlab.pdfgen import canvas

from build_market_pdf import (AMBER, BG, H, INK, M, MUTED, PANEL, RED, RULE, SKY, TEAL, VIOLET, W, X,
                              bubble, chip, circ, glow, grad_rrect, heart, label, lgrad, notif,
                              panel_bg, para, rrect, shadow, txt, waves)
from build_market_pdf import page_bg as _page_bg
from build_market_pdf import title

OUT = Path(__file__).resolve().parent / "Lifeline-EchoStep-Shoe-Concept.pdf"
WHITE = X("#FFFFFF")
CORAL = X("#FF6B5A")


def page_bg(c, n, section):
    _page_bg(c, n, section)
    c.setFillColor(BG)
    c.rect(M + 70, H - 34, 280, 12, stroke=0, fill=1)
    txt(c, M + 74, H - 29, "·  ECHOSTEP SHOE CONCEPT", "AvMed", 7.5, MUTED, cs=1)
    c.setFillColor(BG)
    c.rect(M, 10, 560, 14, stroke=0, fill=1)
    txt(c, M, 18, "Concept document, Dec 2026. Maps and traces are illustrative; prices are reported figures from cited "
        "sources; BOM and targets are estimates.", "AvReg", 6.6, MUTED)


# ── vector shoe ─────────────────────────────────────────────────────────


def shoe(c, x, y, s=1.0, pitch=0.0, body=X("#F4F1EC"), accent=VIOLET, beams=True, beam_len=150, pod=True):
    """Side-view sneaker, toe pointing right. (x, y) = heel bottom. pitch in degrees (+ = toe up)."""
    c.saveState()
    c.translate(x, y)
    c.rotate(pitch)
    c.scale(s, s)
    # beams first (behind shoe)
    if beams and pod:
        bx, by = 150, 30
        for i, (r, a) in enumerate(((beam_len, 0.07), (beam_len * 0.72, 0.09), (beam_len * 0.45, 0.12))):
            c.setFillColor(SKY)
            c.setFillAlpha(a)
            c.wedge(bx - r, by - r, bx + r, by + r, -15 - 15, 30, stroke=0, fill=1)
        c.setFillAlpha(1)
        c.setStrokeColor(SKY)
        c.setLineWidth(1.0)
        c.setDash(2, 3)
        for r in (beam_len * 0.3, beam_len * 0.6, beam_len * 0.9):
            c.setStrokeAlpha(0.7)
            c.arc(bx - r, by - r, bx + r, by + r, -30, 30)
        c.setDash()
        c.setStrokeAlpha(1)
    # sole
    c.setFillColor(X("#2A2F38"))
    p = c.beginPath()
    p.moveTo(6, 0); p.lineTo(150, 0); p.curveTo(170, 0, 178, 8, 176, 18); p.lineTo(4, 18)
    p.curveTo(-2, 14, -2, 4, 6, 0); p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(X("#E9E4DC"))
    p = c.beginPath()
    p.moveTo(4, 12); p.lineTo(172, 12); p.curveTo(176, 16, 175, 22, 170, 24); p.lineTo(6, 24); p.curveTo(0, 22, 0, 14, 4, 12); p.close()
    c.drawPath(p, stroke=0, fill=1)
    # upper
    def upper(q):
        q.moveTo(6, 24)
        q.curveTo(0, 50, 2, 82, 14, 96)     # heel counter
        q.curveTo(26, 104, 46, 100, 58, 92)  # collar
        q.curveTo(74, 80, 92, 66, 120, 52)   # tongue / laces slope
        q.curveTo(146, 40, 168, 36, 170, 24)  # toe box
        q.close()
    lgrad(c, upper, 0, 100, 0, 24, (body, X("#DCD6CC")))
    c.setStrokeColor(X("#C9C1B4")); c.setLineWidth(1.2)
    p = c.beginPath(); upper(p); c.drawPath(p, stroke=1, fill=0)
    # heel tab + swoosh-free accent stripe
    c.setFillColor(accent)
    p = c.beginPath(); p.moveTo(10, 60); p.curveTo(40, 50, 80, 46, 128, 40); p.lineTo(132, 46); p.curveTo(80, 54, 40, 60, 12, 70); p.close()
    c.drawPath(p, stroke=0, fill=1)
    rrect(c, 4, 70, 10, 26, 4, fill=accent)
    # laces
    c.setStrokeColor(X("#9C9488")); c.setLineWidth(1.6); c.setLineCap(1)
    for i in range(5):
        lx = 66 + i * 11
        ly = 86 - i * 7.5
        c.line(lx - 5, ly - 4, lx + 6, ly + 3)
    if pod:
        # toe pod with two transducers (HC-SR04 style) facing forward/down
        c.saveState(); c.translate(150, 30); c.rotate(-15)
        rrect(c, -18, -10, 30, 22, 5, fill=X("#2F6DB5"))
        circ(c, 14, -3, 6, fill=X("#C9CDD3")); circ(c, 14, -3, 3.6, fill=X("#59606B"))
        circ(c, 14, 7, 6, fill=X("#C9CDD3")); circ(c, 14, 7, 3.6, fill=X("#59606B"))
        c.restoreState()
        # heel IMU/MCU pod
        rrect(c, -6, 30, 14, 30, 5, fill=INK)
        circ(c, 1, 52, 2.4, fill=accent)
    c.restoreState()


def footprint(c, x, y, s=1.0, ang=0, col=MUTED, a=0.35):
    c.saveState(); c.translate(x, y); c.rotate(ang)
    c.setFillColor(col); c.setFillAlpha(a)
    c.ellipse(-4 * s, -9 * s, 4 * s, 3 * s, stroke=0, fill=1)
    c.ellipse(-3.4 * s, 4 * s, 3.4 * s, 10 * s, stroke=0, fill=1)
    c.restoreState()


# ── isometric point cloud room ──────────────────────────────────────────


def iso_fn(ox, oy, k):
    cs, sn = math.cos(math.radians(30)), math.sin(math.radians(30))
    return lambda x, y, z: (ox + (x - y) * cs * k, oy + (x + y) * sn * k + z * k)


def room_cloud(c, ox, oy, k, dense=1.0, hazards=True, path=True, seed=3):
    """Room 5 x 4 m. Points coloured by height. Returns iso function."""
    P = iso_fn(ox, oy, k)
    rnd = random.Random(seed)

    def pts(n, gen, col, r=0.9, a=0.85):
        c.saveState(); c.setFillColor(col)
        for _ in range(int(n * dense)):
            x, y, z = gen()
            sx, sy = P(x, y, z)
            c.setFillAlpha(a * (0.55 + 0.45 * rnd.random()))
            c.circle(sx, sy, r, stroke=0, fill=1)
        c.restoreState()
    # floor (sparse, where walked)
    pts(520, lambda: (rnd.uniform(0, 5), rnd.uniform(0, 4), rnd.gauss(0, 0.006)), TEAL, 0.8, 0.55)
    # back walls (x=0 plane and y=0 plane drawn as far walls: use y=4 and x=0)
    pts(380, lambda: (rnd.uniform(0, 5), 4.0 + rnd.gauss(0, 0.01), rnd.uniform(0, 1.4) ** 1.3), SKY, 0.9, 0.75)
    pts(300, lambda: (0.0 + rnd.gauss(0, 0.01), rnd.uniform(0, 4), rnd.uniform(0, 1.4) ** 1.3), SKY, 0.9, 0.75)
    # sofa against back wall
    pts(260, lambda: (rnd.uniform(1.0, 3.0), rnd.uniform(3.2, 3.9), rnd.choice((0.45, rnd.uniform(0, 0.45)))), VIOLET, 1.0, 0.85)
    # rug (raised 1.5 cm) with an edge that's a trip hazard
    pts(240, lambda: (rnd.uniform(1.2, 3.4), rnd.uniform(1.4, 2.8), 0.02 + rnd.gauss(0, 0.004)), AMBER, 0.9, 0.7)
    # coffee table legs / chair
    for (lx, ly) in ((3.9, 0.9), (4.3, 0.9), (3.9, 1.3), (4.3, 1.3)):
        pts(16, lambda lx=lx, ly=ly: (lx + rnd.gauss(0, 0.015), ly + rnd.gauss(0, 0.015), rnd.uniform(0, 0.45)), AMBER, 1.0, 0.9)
    pts(70, lambda: (rnd.uniform(3.85, 4.35), rnd.uniform(0.85, 1.35), 0.45 + rnd.gauss(0, 0.01)), AMBER, 1.0, 0.85)
    # cord across floor
    pts(40, lambda: (lambda t: (0.6 + t * 1.2, 0.7 + 0.25 * math.sin(t * 6), 0.01))(rnd.random()), CORAL, 1.1, 0.95)
    # step-down into hallway (x>4.6 lower floor)
    pts(80, lambda: (rnd.uniform(4.6, 5.0), rnd.uniform(2.6, 3.6), -0.16 + rnd.gauss(0, 0.004)), CORAL, 0.9, 0.8)
    # outline room edges faintly
    c.saveState(); c.setStrokeColor(RULE); c.setLineWidth(0.7); c.setDash(2, 3)
    for a, b in (((0, 0, 0), (5, 0, 0)), ((5, 0, 0), (5, 4, 0)), ((0, 0, 0), (0, 4, 0)), ((0, 4, 0), (5, 4, 0))):
        c.line(*P(*a), *P(*b))
    c.restoreState()
    if path:
        route = [(0.4, 0.3), (1.0, 0.9), (1.6, 1.2), (2.3, 1.1), (3.1, 1.0), (3.5, 1.7), (3.8, 2.4), (4.2, 3.0), (4.5, 3.1)]
        c.saveState(); c.setStrokeColor(INK); c.setLineWidth(1.2); c.setDash(1, 3); c.setLineCap(1)
        p = c.beginPath(); p.moveTo(*P(*route[0], 0))
        for q in route[1:]:
            p.lineTo(*P(*q, 0))
        c.drawPath(p, stroke=1, fill=0); c.restoreState()
        for i, q in enumerate(route):
            sx, sy = P(*q, 0)
            footprint(c, sx + (3 if i % 2 else -3), sy, 0.6, ang=-55, col=INK, a=0.5)
    if hazards:
        for (hx, hy, hz, lab) in ((1.2, 2.1, 0.02, "Rug edge +1.5 cm"), (1.2, 0.85, 0.01, "Cord on floor"),
                                  (4.6, 3.1, 0.0, "Step down 16 cm"), (4.1, 1.1, 0.45, "Table legs")):
            sx, sy = P(hx, hy, hz)
            glow(c, sx, sy, 16, RED, a=0.45)
            circ(c, sx, sy, 4, fill=RED)
            circ(c, sx, sy, 1.6, fill=WHITE)
            rrect(c, sx + 8, sy + 6, len(lab) * 4.1 + 12, 14, 7, fill=INK)
            txt(c, sx + 14, sy + 10, lab, "AvDemi", 6.6, WHITE)
    return P


# ── pages ───────────────────────────────────────────────────────────────


def cover(c):
    grad_rrect(c, 0, 0, W, H, 0, X("#0E1830"), X("#1D2E52"))
    glow(c, W * 0.70, H * 0.42, 300, VIOLET, a=0.28)
    room_cloud(c, W * 0.70, H * 0.14, 62, dense=1.1, hazards=False, path=False, seed=5)
    shoe(c, W * 0.47, 96, 1.35, pitch=8, beam_len=210)
    circ(c, M + 8, H - 52, 9, fill=RED); heart(c, M + 8, H - 52.5, 9, WHITE)
    txt(c, M + 24, H - 56, "LIFELINE", "AvBold", 12, WHITE, cs=2.4)
    label(c, M, H - 150, "New product concept · shoe-based", X("#B9A8FF"), 8)
    txt(c, M, H - 196, "EchoStep", "AvBold", 48, WHITE)
    para(c, M, H - 228, "Sonar in your shoe. Every step sweeps the room like a lidar, builds a 3D map of your home, and "
         "warns you about what you're about to trip over.", "AvReg", 13, X("#C9D3E6"), 300, 18)
    y = 196
    for k, v in (("Core insight", "Your gait is the scanner"), ("Prototype", "HC-SR04 + IMU + Nano, buildable today"),
                 ("Fills", "Trips, steps, gait decline, falls"), ("Price gap", "InnoMake ultrasonic shoe ~€3,200 a pair")):
        label(c, M, y, k, X("#8EA0C2"), 6.8)
        txt(c, M, y - 15, v, "AvDemi", 10.5, WHITE)
        y -= 34


def why_page(c, n):
    page_bg(c, n, "The idea")
    title(c, "01 · Why a shoe", "The foot is the best seat in the house for fall prevention",
          "Pendants sit on the chest, cameras sit on the ceiling. Trip hazards live at ankle height, which is exactly where a shoe is.")
    cards = [
        ("Worn when it matters", "Falls happen while moving. Shoes go on to move; pendants come off. A shoe sensor is on the "
         "body during exactly the minutes of risk.", TEAL),
        ("Sees the trip before it happens", "A toe-mounted sonar looks at the next 0.3–2 m of floor: rug edges, cords, "
         "steps and table legs, the things a camera on the ceiling misses.", AMBER),
        ("The gait is the scanner", "Every stride pitches the foot about -15° to +30°. A fixed sensor on the toe nods up and "
         "down like a scanning lidar, for free, 50+ times a minute.", VIOLET),
        ("Not a medical device to look at", "It's a sneaker or a house slipper. Non-users reject devices that look medical; "
         "nobody rejects shoes.", RED),
    ]
    cw = (W - 2 * M - 3 * 12) / 4
    for i, (h1, body, col) in enumerate(cards):
        x = M + i * (cw + 12)
        y, h = 336, H - 150 - 336 + 10
        shadow(c, x, y, cw, h, 14, a=0.015)
        rrect(c, x, y, cw, h, 14, fill=PANEL)
        rrect(c, x, y + h - 5, cw, 5, 2.5, fill=col)
        yy = para(c, x + 16, y + h - 32, h1, "AvBold", 12, INK, cw - 32, 15)
        para(c, x + 16, yy - 6, body.replace("−", "-"), "AvReg", 8.8, MUTED, cw - 32, 12.2)
    bx, by, bw, bh = M, 214, W - 2 * M, 110
    panel_bg(c, bx, by, bw, bh, X("#E8EFF8"), X("#F7F4EE"))
    c.saveState(); p = c.beginPath(); p.roundRect(bx, by, bw, bh, 16); c.clipPath(p, stroke=0, fill=0)
    fy = by + 26
    c.setFillColor(X("#E6DCCB")); c.rect(bx, by, bw, fy - by, stroke=0, fill=1)
    for i, (px, pitch) in enumerate(((bx + 40, 12), (bx + 200, 0), (bx + 360, -12))):
        shoe(c, px, fy + (5 if pitch < 0 else 0), 0.5, pitch=pitch, beam_len=150 if i < 2 else 190)
    rrect(c, bx + 520, fy, 150, 5, 2, fill=AMBER)
    c.restoreState()
    glow(c, bx + 522, fy + 5, 16, RED, a=0.5)
    circ(c, bx + 522, fy + 5, 3.5, fill=RED)
    rrect(c, bx + 470, fy + 46, 196, 18, 9, fill=INK)
    txt(c, bx + 480, fy + 52, "Rug edge 55 cm ahead: buzz + voice warning", "AvDemi", 7, WHITE)
    txt(c, bx + 16, by + bh - 18, "HEEL STRIKE  ·  FOOT FLAT  ·  HEEL OFF: THE BEAM SWEEPS THE FLOOR AHEAD", "AvDemi", 6.6, MUTED, cs=1)
    stats = [("~1/3", "of older adults' falls are trips or slips", "combined estimate"),
             ("37,991", "ED visits per year, ages 65+, for falls on rugs and carpets", "PMC / CPSC data"),
             ("72.8%", "of those rug and carpet falls happened at home", "same study"),
             ("0.5–2%", "position error per distance walked for foot-mounted IMUs with zero-velocity updates", "published PDR studies")]
    sw = (W - 2 * M - 3 * 12) / 4
    for i, (big, s, src) in enumerate(stats):
        x = M + i * (sw + 12)
        rrect(c, x, 52, sw, 150, 14, fill=INK)
        txt(c, x + 16, 160, big, "AvBold", 26, WHITE)
        para(c, x + 16, 138, s, "AvReg", 8.6, X("#C9D3E6"), sw - 32, 11.6)
        txt(c, x + 16, 66, src, "AvDemi", 6.8, X("#B9A8FF"))


def gait_page(c, n):
    page_bg(c, n, "How it scans")
    title(c, "02 · The gait is the scanner", "One step = one vertical sonar sweep",
          "The HC-SR04 is fixed to the toe, angled 15° down. As the foot rolls through a step, the beam sweeps from the wall ahead "
          "down to the floor at your feet, while the IMU knows exactly where the shoe is pointing.")
    phases = [("Heel strike", 14, "Beam tilts up: hits the wall or furniture ahead, 1–4 m", SKY),
              ("Foot flat", 0, "Zero-velocity moment: IMU drift is reset (ZUPT). Beam reads floor about 1 m ahead", TEAL),
              ("Heel off", -14, "Beam drops to the floor 30–60 cm ahead: rug edges, cords, a step down", AMBER),
              ("Swing", 6, "Foot is in the air: beam scans the gap between floor and obstacle height", VIOLET)]
    pw = (W - 2 * M - 3 * 12) / 4
    for i, (nm, pitch, d, col) in enumerate(phases):
        x = M + i * (pw + 12)
        y0, h0 = 150, 290
        panel_bg(c, x, y0, pw, h0, X("#E8EFF8"), X("#F7F4EE"))
        fy = y0 + 112
        c.saveState(); p = c.beginPath(); p.roundRect(x, y0, pw, h0, 16); c.clipPath(p, stroke=0, fill=0)
        c.setFillColor(X("#E6DCCB")); c.rect(x, y0, pw, fy - y0, stroke=0, fill=1)
        lift = 16 if nm == "Swing" else 0
        shoe(c, x + 14, fy + lift + (6 if pitch < 0 else 0), 0.62, pitch=pitch, beam_len=150)
        # wall
        c.setFillColor(X("#C9D2DE")); c.rect(x + pw - 14, fy, 14, h0, stroke=0, fill=1)
        c.restoreState()
        circ(c, x + 22, y0 + h0 - 22, 11, fill=col)
        txt(c, x + 22, y0 + h0 - 26, str(i + 1), "AvBold", 10, WHITE, "c")
        txt(c, x + 40, y0 + h0 - 26, nm, "AvBold", 11, INK)
        txt(c, x + 16, y0 + h0 - 46, f"foot pitch {pitch:+d}°", "MonoB", 8, col)
        para(c, x + 16, y0 + 70, d, "AvReg", 8.4, INK, pw - 32, 11.4)
    rrect(c, M, 52, W - 2 * M, 84, 14, fill=INK)
    label(c, M + 16, 116, "Why this is new", X("#B9A8FF"))
    para(c, M + 16, 98, "Scanning lidars spend money and power on a motor to nod the sensor. Walking already does it. "
         "InnoMake's ultrasonic shoe only warns about what is in front right now; EchoStep remembers every echo, stitched "
         "together by foot-mounted dead reckoning, and builds a persistent 3D map of the home.", "AvReg", 9, WHITE, W - 2 * M - 32, 12.6)


def math_page(c, n):
    page_bg(c, n, "How it maps")
    title(c, "03 · From echo to 3D point", "Pose + range = a point in the room",
          "Standard foot-mounted inertial navigation (zero-velocity updates at each foot-flat) gives the shoe's position. "
          "Each sonar range is then projected along the beam into a voxel map.")
    steps = [("IMU 200 Hz", "MPU-6050 accel + gyro on the heel", TEAL),
             ("Orientation", "gyro integration, gravity-corrected (Mahony filter)", TEAL),
             ("Step + ZUPT", "foot-flat detected, velocity reset to 0", TEAL),
             ("Position", "double-integrate between foot-flats", VIOLET),
             ("Sonar 20 Hz", "HC-SR04 range r, median of 3", SKY),
             ("Project", "p = pos + R · (toe offset + r · beam axis)", VIOLET),
             ("Voxel map", "5 cm cells, hit/miss log-odds", AMBER),
             ("Hazards", "rules on the map: edges, drops, clutter", RED)]
    bw = (W - 2 * M - 7 * 10) / 8
    for i, (h1, d, col) in enumerate(steps):
        x = M + i * (bw + 10)
        rrect(c, x, 330, bw, 96, 10, fill=col, alpha=0.1)
        rrect(c, x, 422, bw, 4, 2, fill=col)
        para(c, x + 10, 404, h1, "AvBold", 8.8, INK, bw - 16, 11)
        para(c, x + 10, 378, d, "AvReg", 7.4, MUTED, bw - 16, 9.8)
    # formula card
    rrect(c, M, 52, 360, 262, 14, fill=INK)
    label(c, M + 16, 294, "The one equation", X("#B9A8FF"))
    txt(c, M + 16, 254, "p  =  x  +  R ( o + r · u )", "MonoB", 15, WHITE)
    defs = [("p", "3D point hit by the echo"), ("x", "shoe position from ZUPT dead reckoning"),
            ("R", "shoe orientation from the IMU"), ("o", "toe-pod offset from the IMU (fixed, ~25 cm)"),
            ("r", "sonar range, 2–400 cm"), ("u", "beam axis: forward, 15° down")]
    y = 226
    for k, v in defs:
        txt(c, M + 16, y, k, "MonoB", 9, X("#FFB3B5"))
        txt(c, M + 40, y, v, "AvReg", 8.6, X("#C9D3E6"))
        y -= 17
    para(c, M + 16, 106, "The HC-SR04's cone is wide (about 15° each side), so each echo is really a small arc. We mark the "
         "whole arc as 'occupied at range r' and the cone before it as free space. That is how sonar mapping worked on "
         "1990s robots, and it is enough for floor-level hazards.", "AvReg", 8, X("#C9D3E6"), 328, 10.8)
    # beam diagram
    bx, bw2 = M + 376, W - M - (M + 376)
    panel_bg(c, bx, 52, bw2, 262, X("#E8EFF8"), X("#F7F4EE"))
    fy = 52 + 60
    c.saveState(); p = c.beginPath(); p.roundRect(bx, 52, bw2, 262, 16); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(X("#E6DCCB")); c.rect(bx, 52, bw2, fy - 52, stroke=0, fill=1)
    shoe(c, bx + 24, fy, 0.75, pitch=-6, beam_len=300)
    rrect(c, bx + 240, fy, 160, 6, 2, fill=AMBER)
    c.restoreState()
    hx, hy = bx + 242, fy + 6
    glow(c, hx, hy, 18, RED, a=0.5)
    circ(c, hx, hy, 3.5, fill=RED)
    rrect(c, hx - 10, hy + 18, 104, 16, 8, fill=INK)
    txt(c, hx - 4, hy + 23, "echo: r = 58 cm, point p", "AvDemi", 7, WHITE)
    txt(c, bx + 300, fy + 12, "RUG", "AvDemi", 6.4, MUTED, "c", cs=1)
    txt(c, bx + 16, 52 + 262 - 22, "WHAT ONE PING SEES", "AvDemi", 6.8, MUTED, cs=1.2)
    txt(c, bx + 16, 52 + 262 - 36, "Cone of free space, then a hit at range r", "AvReg", 8, INK)


def map_page(c, n):
    page_bg(c, n, "The map")
    title(c, "04 · What you get after one walk around the room", "A 3D sonar map with the trip hazards pinned",
          "Illustrative render. Points are coloured by height: floor, low obstacles, furniture, walls. The dotted line is the walked path.")
    x, y, w, h = M, 52, 500, 400
    panel_bg(c, x, y, w, h, X("#EEF1F7"), X("#F8F6F1"))
    room_cloud(c, x + 250, y + 40, 62, dense=1.0, hazards=True, path=True, seed=11)
    lx = x + 16
    for i, (s, col) in enumerate((("Floor", TEAL), ("Rug / low obstacle", AMBER), ("Furniture", VIOLET), ("Walls", SKY), ("Hazard", CORAL))):
        circ(c, lx + 4, y + h - 22 - i * 14, 3.5, fill=col)
        txt(c, lx + 12, y + h - 25 - i * 14, s, "AvMed", 7.4, INK)
    rx, rw = x + w + 16, W - M - (x + w + 16)
    rrect(c, rx, 52, rw, 400, 14, fill=PANEL)
    label(c, rx + 16, 432, "Hazard rules on the map", RED)
    rules = [("Edge", "floor height jumps 1–4 cm inside 10 cm: rug edge or threshold"),
             ("Drop", "floor falls more than 8 cm: a step or curb ahead"),
             ("Clutter", "returns under 30 cm high in a walking lane: cord, shoes, box"),
             ("Pinch", "walking lane narrower than 60 cm between objects"),
             ("New", "an object that wasn't on yesterday's map")]
    yy = 412
    for k, v in rules:
        txt(c, rx + 16, yy, k, "AvBold", 9, INK)
        yy = para(c, rx + 70, yy, v, "AvReg", 8.2, MUTED, rw - 86, 11) - 8
    rrect(c, rx + 12, 66, rw - 24, 150, 10, fill=VIOLET, alpha=0.08)
    label(c, rx + 24, 198, "Persistence is the product", VIOLET)
    para(c, rx + 24, 180, "Every walk refines the same map. 'New' objects (a bag left by the door) get a voice warning the "
         "first time you approach them. The family app gets a weekly home-hazard report, like a free OT home assessment.",
         "AvReg", 8.4, INK, rw - 48, 11.6)


def proto_page(c, n):
    page_bg(c, n, "Prototype")
    title(c, "05 · Build it today from the kit", "A clip-on toe pod and a heel pod",
          "Hackathon version straps to any sneaker with velcro. Tethered over USB for the demo, or over BLE using the "
          "ESP32 from the existing pendant build.")
    x, y, w, h = M, 52, 430, 400
    panel_bg(c, x, y, w, h, X("#EFEAF9"), X("#F8F6F1"))
    shoe(c, x + 40, y + 150, 1.55, pitch=0, beam_len=110)

    def call(px, py, lx, ly, s, anchor="l"):
        c.saveState(); c.setStrokeColor(MUTED); c.setLineWidth(0.7); c.line(px, py, lx, ly); c.restoreState()
        circ(c, px, py, 2.4, fill=INK)
        txt(c, lx + (4 if anchor == "l" else -4), ly - 3, s, "AvDemi", 7.8, INK, anchor)
    s = 1.55
    call(x + 40 + 150 * s, y + 150 + 34 * s, x + w - 14, y + 360, "HC-SR04 #1: toe, 15° down", "r")
    call(x + 40 + 1 * s, y + 150 + 50 * s, x + 30, y + 360, "Heel pod: Nano + MPU-6050", "l")
    call(x + 40 + 120 * s, y + 150 + 52 * s, x + 250, y + 330, "HC-SR04 #2 (option): side, 45°")
    call(x + 40 + 60 * s, y + 150 + 70 * s, x + 120, y + 330, "Buzzer = haptic stand-in")
    rrect(c, x + 16, y + 16, w - 32, 96, 10, fill=PANEL)
    label(c, x + 28, y + 94, "Pod contents (all from the kit)", VIOLET)
    items = ["Arduino Nano (or the Nano with onboard IMU)", "MPU-6050 6-axis IMU, I2C", "1–2× HC-SR04, fired alternately to avoid crosstalk",
             "Active buzzer (warning), USB power bank 5 V in a sock clip"]
    yy = y + 78
    for it in items:
        circ(c, x + 31, yy + 3, 2, fill=VIOLET)
        txt(c, x + 38, yy, it, "AvReg", 8, INK)
        yy -= 13
    # pin map + timing
    rx, rw = x + w + 16, W - M - (x + w + 16)
    rrect(c, rx, 236, rw, 216, 14, fill=PANEL)
    label(c, rx + 16, 432, "Nano pin map", RED)
    rows = [("A4 / A5", "MPU-6050 SDA / SCL"), ("D2 / D3", "HC-SR04 #1 trig / echo"), ("D4 / D5", "HC-SR04 #2 trig / echo"),
            ("D8", "Active buzzer"), ("D7", "Button: start / stop mapping"), ("USB", "115200 baud JSON, or BLE via ESP32")]
    yy = 412
    for k, v in rows:
        txt(c, rx + 16, yy, k, "MonoB", 8.4, RED)
        txt(c, rx + 86, yy, v, "AvReg", 8.4, INK)
        yy -= 20
    rrect(c, rx, 52, rw, 172, 14, fill=INK)
    label(c, rx + 16, 204, "Timing budget", X("#B9A8FF"))
    tl = [("IMU", "200 Hz, every 5 ms"), ("Sonar", "~20 Hz per sensor; each ping waits up to 25 ms for the echo"),
          ("Packet", '{"t":ms,"ax":..,"gz":..,"r1":58,"r2":0}'), ("Laptop", "pose + voxel map + hazard rules in Python")]
    yy = 184
    for k, v in tl:
        txt(c, rx + 16, yy, k, "AvDemi", 8.4, WHITE)
        yy = para(c, rx + 70, yy, v, "AvReg", 7.8, X("#C9D3E6"), rw - 86, 10.4) - 8


def experience_page(c, n):
    page_bg(c, n, "What the user gets")
    title(c, "06 · Six features from one sensor pair", "Warn, guide, measure, alert, report, remember",
          "The local AI voice from the Lifeline Core speaks the warnings; the haptic buzz in the shoe works when nobody is listening.")
    feats = [("Trip warning", "Approaching a mapped cord or rug edge: two short buzzes, then 'Careful, cord by the sofa.'", AMBER),
             ("Step and curb", "Drop of more than 8 cm detected ahead: long buzz plus 'Step down ahead.'", RED),
             ("Night path", "Getting up at 3 am in slippers: the map already knows the safe route to the bathroom.", VIOLET),
             ("Gait score", "Stride length, speed and variability from the same IMU; weekly steadiness trend to family.", TEAL),
             ("Fall alert", "Shoe IMU sees impact, then a foot that stops moving: the Lifeline voice check-in starts.", RED),
             ("Home report", "Weekly map with hazards pinned, sent to family or an OT. 'Three new cords in the hallway.'", SKY)]
    cw = (W - 2 * M - 2 * 12) / 3
    for i, (h1, body, col) in enumerate(feats):
        x = M + (i % 3) * (cw + 12)
        y = H - 150 - (i // 3 + 1) * 148 + 8
        shadow(c, x, y, cw, 136, 14, a=0.015)
        rrect(c, x, y, cw, 136, 14, fill=PANEL)
        circ(c, x + 26, y + 108, 13, fill=col, alpha=0.15)
        circ(c, x + 26, y + 108, 5, fill=col)
        txt(c, x + 48, y + 104, h1, "AvBold", 11.4, INK)
        para(c, x + 16, y + 78, body, "AvReg", 8.8, MUTED, cw - 32, 12)
    bubble(c, M, 56, 300, "Careful, Margaret. There's a cord on the floor by the sofa, about two steps ahead.",
           fill=VIOLET, ink=WHITE, who="Lifeline · from the shoe map", whocol=X("#E3DBFF"))
    notif(c, W - M - 260, 52, 260, "Weekly home report", "3 new hazards: hallway cord, bath mat edge, box by the door. Gait steady.", accent=TEAL)


def limits_page(c, n):
    page_bg(c, n, "Honest limits")
    title(c, "07 · What an HC-SR04 can and can't do", "It's a sonar sketch, not a lidar scan",
          "Being upfront about this in the pitch makes the rest credible. Every limit has a prototype workaround and a production fix.")
    rows = [("Wide beam (~15° each side)", "Blurry points, not crisp edges", "Arc-based occupancy; many passes average it out", "Narrow-beam MEMS ultrasonic or ToF"),
            ("~20 pings/s per sensor", "Sparse map from one walk", "Persistence: the map fills in over days", "Faster MEMS ToF sensors"),
            ("Soft surfaces absorb sound", "Curtains, sofas under-read", "Treat 'no echo' as unknown, not free", "Add a tiny laser ToF for the floor"),
            ("Two sensors crosstalk", "Ghost readings", "Fire them alternately, 30 ms apart", "Coded chirps"),
            ("IMU drift", "Map smears over long walks", "ZUPT every step (0.5–2% of distance)", "Loop closure on the map; second shoe"),
            ("Bulky module (45 × 20 mm)", "Looks like a gadget", "Clip-on pod for the demo", "Sensor window molded into the toe"),
            ("People wear slippers at home", "No shoe = no map at night", "Slipper variant of the pod", "Slipper SKU with the same core")]
    heads = [("LIMIT", 170), ("EFFECT", 150), ("PROTOTYPE WORKAROUND", 200), ("PRODUCT FIX", 160)]
    rrect(c, M, 52, W - 2 * M, H - 150 - 52 + 14, 14, fill=PANEL)
    xx = M + 16
    for h_, wcol in heads:
        label(c, xx, H - 152, h_, MUTED, 6.6)
        xx += wcol
    y = H - 188
    for i, r in enumerate(rows):
        if i % 2 == 0:
            rrect(c, M + 8, y - 12, W - 2 * M - 16, 38, 8, fill=BG)
        xx = M + 16
        for j, (v, (h_, wcol)) in enumerate(zip(r, heads)):
            para(c, xx, y + 8, v, "AvDemi" if j == 0 else "AvReg", 8.4, INK if j != 3 else VIOLET, wcol - 14, 10.8)
            xx += wcol
        y -= 46


def compete_page(c, n):
    page_bg(c, n, "Competitors")
    title(c, "08 · Closest competitor and non-competitors", "Nobody maps the home from the foot",
          "Ultrasonic obstacle warning exists for blind users at premium prices. Shoe GPS exists for dementia. Nobody combines a "
          "persistent home map, trip warnings, gait and fall alerts for older adults.")
    cards = [
        ("Closest competitor", "InnoMake (Tec-Innovation)", "~€3,200 per pair (reported)",
         "Ultrasonic sensors on the toe detect obstacles up to ~4 m and warn by vibration; built for blind and low-vision users.",
         "We remember what we sense: a 3D home map, hazard history, gait and fall alerts, at a fraction of the price.", RED),
        ("Close competitor", "WeWALK Smart Cane 2", "£849 ex-VAT (RNIB)",
         "Ultrasonic sensor on a cane for upper-body obstacles, with audio and vibration alerts.",
         "Cane-height only and needs a cane; we watch the floor where trips start.", RED),
        ("Closest non-competitor", "GPS SmartSole (insole)", "$359 + $29.95/mo plan",
         "GPS tracker hidden in an insole for people with dementia who wander.",
         "Proves seniors keep shoe tech on. We add indoor sensing and need no monthly plan.", SKY),
        ("Non-competitor", "Phone LiDAR room scan", "Built into Pro iPhones",
         "Dense, accurate 3D room scans, but only when someone walks around holding the phone up.",
         "Ours scans passively, every day, without anyone doing anything.", SKY),
    ]
    cw = (W - 2 * M - 12) / 2
    for i, (kind, name, price, what, edge, col) in enumerate(cards):
        x = M + (i % 2) * (cw + 12)
        y = H - 166 - (i // 2 + 1) * 140 + 14
        shadow(c, x, y, cw, 128, 14, a=0.015)
        rrect(c, x, y, cw, 128, 14, fill=PANEL)
        rrect(c, x, y, 5, 128, 2.5, fill=col)
        label(c, x + 18, y + 108, kind, col)
        txt(c, x + 18, y + 90, name, "AvBold", 12, INK)
        txt(c, x + cw - 16, y + 90, price, "AvDemi", 8, col, "r")
        yy = para(c, x + 18, y + 72, what, "AvReg", 8.4, MUTED, cw - 36, 11.2) - 4
        txt(c, x + 18, yy, "OUR EDGE", "AvDemi", 6.6, col, cs=1)
        para(c, x + 72, yy, edge, "AvMed", 8.4, INK, cw - 90, 11.2)
    # mini matrix
    y0 = 52
    rrect(c, M, y0, W - 2 * M, 96, 14, fill=INK)
    cols = ["", "Maps home", "Trip warning", "Gait score", "Fall alert", "For seniors", "Price"]
    rows = [("EchoStep", ["yes", "yes", "yes", "yes", "yes", "~$199 target"]),
            ("InnoMake", ["no", "yes", "no", "no", "no", "~€3,200"]),
            ("SmartSole", ["no", "no", "no", "no", "yes", "$359 + plan"])]
    cw2 = (W - 2 * M - 32) / 7
    for j, h_ in enumerate(cols):
        txt(c, M + 16 + j * cw2, y0 + 76, h_.upper(), "AvDemi", 6.4, X("#9FB3D8"), cs=1)
    for i, (nm, vals) in enumerate(rows):
        yy = y0 + 56 - i * 18
        txt(c, M + 16, yy, nm, "AvBold", 8.8, WHITE)
        for j, v in enumerate(vals):
            col = TEAL if v == "yes" else (X("#6B7A99") if v == "no" else WHITE)
            if v in ("yes", "no"):
                circ(c, M + 16 + (j + 1) * cw2 + 4, yy + 3, 4, fill=col)
            else:
                txt(c, M + 16 + (j + 1) * cw2, yy, v, "AvDemi", 8, WHITE)


def plan_page(c, n):
    page_bg(c, n, "Build & demo")
    title(c, "09 · Hackathon build plan and demo", "Walk a lap, watch the room appear",
          "Demo: a teammate wearing the pod walks a lap around the judging table. The laptop draws the 3D point cloud live; "
          "the ESP32-S3 screen shows the top-down hazard map; the shoe buzzes at a taped-down 'rug edge'.")
    blocks = [("A · Shoe pod", TEAL, [("0–2 h", "Nano + MPU-6050 at 200 Hz; HC-SR04 at 20 Hz; JSON over USB"),
                                      ("2–4 h", "Velcro toe and heel pods; alternate two sonars; buzzer"),
                                      ("4–6 h", "BLE via ESP32 if time; cable-managed tether otherwise")]),
              ("B · Pose", VIOLET, [("0–2 h", "Orientation filter; step + foot-flat detector"),
                                    ("2–4 h", "ZUPT dead reckoning; test on a 5 m tape line"),
                                    ("4–6 h", "Tune: aim for under 10 cm error over a lap")]),
              ("C · Map", AMBER, [("0–2 h", "Project echoes to points; live 3D view in the browser"),
                                  ("2–4 h", "5 cm voxel grid; edge, drop, clutter rules"),
                                  ("4–6 h", "Top-down map to the ESP32-S3; 'new object' diff")]),
              ("D · Voice + pitch", RED, [("0–2 h", "Hazard events to the Lifeline voice loop"),
                                          ("2–4 h", "Script the warnings; family 'home report' card in the app"),
                                          ("4–6 h", "Rehearse: lap, warning, step-down, fall stomp")])]
    cw = (W - 2 * M - 3 * 12) / 4
    for i, (h1, col, items) in enumerate(blocks):
        x = M + i * (cw + 12)
        y0, hh = 196, H - 150 - 196 + 10
        shadow(c, x, y0, cw, hh, 14, a=0.015)
        rrect(c, x, y0, cw, hh, 14, fill=PANEL)
        rrect(c, x, y0 + hh - 5, cw, 5, 2.5, fill=col)
        txt(c, x + 14, y0 + hh - 28, h1, "AvBold", 11.4, INK)
        y = y0 + hh - 52
        for t, d in items:
            txt(c, x + 14, y, t, "MonoB", 8, col)
            y = para(c, x + 14, y - 12, d, "AvReg", 8.2, INK, cw - 28, 11) - 10
    rrect(c, M, 52, W - 2 * M, 130, 14, fill=INK)
    label(c, M + 16, 162, "Definition of done", X("#B9A8FF"))
    dod = ["One lap around a table produces a recognizable 3D outline of the table and the walls",
           "A taped 'rug edge' and a box on the floor show up as pinned hazards on the map",
           "Walking toward the box a second time triggers a buzz and a spoken warning before the toe reaches it",
           "A stomp-and-stop on the mat starts the Lifeline fall check-in and pushes to the iOS app"]
    y = 142
    for d in dod:
        rrect(c, M + 16, y - 1, 8, 8, 2, stroke=X("#B9A8FF"), lw=1.2)
        y = para(c, M + 32, y, d, "AvReg", 8.8, WHITE, W - 2 * M - 48, 11.6) - 7


def product_page(c, n):
    page_bg(c, n, "Product path")
    title(c, "10 · From clip-on pod to a real shoe", "Two SKUs: a sneaker and a house slipper",
          "Production moves the sensing into the sole. Targets below are estimates for planning, not quotes.")
    # two product renders
    for i, (nm, sub, col, body) in enumerate((("EchoStep Walk", "Sneaker · outdoor + indoor", VIOLET, X("#F4F1EC")),
                                             ("EchoStep Home", "Slipper · night-time + indoor", AMBER, X("#E9DCCB")))):
        x = M + i * 262
        y, w, h = 52, 250, 400
        panel_bg(c, x, y, w, h, X("#EFEAF9") if i == 0 else X("#FBF0DF"), X("#F8F6F1"))
        shoe(c, x + 30, y + 200, 1.05, pitch=0, body=body, accent=col, beam_len=70)
        txt(c, x + 16, y + h - 30, nm, "AvBold", 14, INK)
        txt(c, x + 16, y + h - 46, sub, "AvMed", 8.6, MUTED)
        specs = (["Sensor window in the toe cap", "IMU + BLE SoC in the heel", "Wireless charging pad", "Months of battery"]
                 if i == 0 else ["Soft upper, same toe sensor", "Lights a night path via Lifeline", "Washable shell", "Charges on the nightstand"])
        yy = y + 150
        for s_ in specs:
            circ(c, x + 19, yy + 3, 2.2, fill=col)
            txt(c, x + 27, yy, s_, "AvReg", 8.4, INK)
            yy -= 14
        chip(c, x + 16, y + 16, "~$199 / pair target" if i == 0 else "~$129 / pair target", col)
    rx, rw = M + 2 * 262, W - M - (M + 2 * 262)
    rrect(c, rx, 52, rw, 400, 14, fill=INK)
    label(c, rx + 16, 432, "Kit part to production part", X("#B9A8FF"))
    swaps = [("HC-SR04", "Narrow-beam MEMS ultrasonic ToF in the toe"), ("MPU-6050", "Low-power 6-axis IMU in the heel"),
             ("Arduino Nano", "BLE SoC (nRF / ESP32-C6 class)"), ("Power bank", "Small Li-ion + wireless charging"),
             ("Laptop map", "Lifeline Core runs the map and voice"), ("Buzzer", "Coin haptic motor in the insole")]
    yy = 410
    for a, b in swaps:
        txt(c, rx + 16, yy, a, "AvDemi", 8.6, X("#FFB3B5"))
        yy = para(c, rx + 16, yy - 12, b, "AvReg", 8.2, WHITE, rw - 32, 10.8) - 8
    para(c, rx + 16, 120, "Fits the Lifeline system: the shoe is another 'ear' for the Core, like Halo and Charm. "
         "Risks to test first: drift in real homes, comfort and weight in the toe, and whether seniors keep wearing it "
         "(the SmartSole experience says they do).", "AvReg", 8.2, X("#C9D3E6"), rw - 32, 11)


def sources_page(c, n):
    page_bg(c, n, "Sources")
    title(c, "11 · Sources", "Where the numbers come from", "Price figures are reported, not confirmed quotes; check before external use.")
    src = [("InnoMake smart shoe (Tec-Innovation / TU Graz), price reports", "tugraz.at · sciencetimes.com · gadgetbytenepal.com"),
           ("WeWALK Smart Cane 2 AI, RNIB listing", "shop.rnib.org.uk/products/wewalk-smart-cane-2-ai"),
           ("GPS SmartSole price and plan", "10news.com · aplaceformom.com/blog/elderly-gps-trackers"),
           ("Foot-mounted IMU ZUPT accuracy (MPU9250 <1.2%; 0.49% horizontal; 1.5-2.3%)", "ncbi.nlm.nih.gov/pmc/articles/PMC9027260 · isprs-archives XL-4-239-2014"),
           ("Falls on rugs and carpets, adults 65+ (37,991/yr; 72.8% at home)", "pubmed.ncbi.nlm.nih.gov/22868399"),
           ("Trips and slips ~1/3 of falls (combined estimate)", "helpguide.org/handbook/medical-alert-systems/fall-statistics"),
           ("Seniors reject devices that look medical; 18% wear PERS at all times", "theseniorlist.com/research/medical-alert-device-consumer-usage-study"),
           ("Lifeline market deck and Sentinel prototype plan (companion documents)", "docs/Lifeline-Market-Concepts.pdf · docs/Lifeline-Sentinel-Prototype-Plan.pdf")]
    y = H - 150
    for i, (t, u) in enumerate(src):
        txt(c, M, y, f"{i + 1:02d}", "MonoB", 8, RED)
        txt(c, M + 24, y, t, "AvDemi", 9, INK)
        txt(c, M + 24, y - 12, u, "Mono", 7, MUTED)
        y -= 34


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("Lifeline EchoStep: Shoe Concept")
    c.setAuthor("Lifeline")
    cover(c); c.showPage()
    n = 2
    for fn in (why_page, gait_page, math_page, map_page, proto_page, experience_page, limits_page,
               compete_page, plan_page, product_page, sources_page):
        fn(c, n); c.showPage(); n += 1
    c.save()
    print(f"wrote {OUT} ({n - 1} pages)")


if __name__ == "__main__":
    main()

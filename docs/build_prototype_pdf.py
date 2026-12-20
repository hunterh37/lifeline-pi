"""Build docs/EchoStep-Sentinel-Prototype-Plan.pdf: a buildable-today prototype plan that uses only
the hackathon kit (Arduino Uno/Nano, Raspberry Pi 3-5, Waveshare ESP32-S3 touch display,
Microchip PyKit ruler, laptop + webcam, 37-in-1 sensor kit) plus the existing EchoStep repo.

Run: python3 docs/build_prototype_pdf.py   (reuses drawing helpers from build_market_pdf.py)
"""
import math
from pathlib import Path

from reportlab.pdfgen import canvas

from build_market_pdf import (AMBER, BG, H, HAIR, INK, M, MUTED, NAVY, PANEL, RED, RULE, SKIN, SKY,
                              TEAL, VIOLET, W, X, bubble, chip, circ, device_core, glow, grad_rrect,
                              heart, label, lgrad, notif, panel_bg, para, person_lying, person_stand,
                              rrect, shadow, txt, waves)
from build_market_pdf import page_bg as _page_bg
from build_market_pdf import title

OUT = Path(__file__).resolve().parent / "EchoStep-Sentinel-Prototype-Plan.pdf"


def page_bg(c, n, section):
    _page_bg(c, n, section)
    c.setFillColor(BG)
    c.rect(M + 70, H - 34, 260, 12, stroke=0, fill=1)
    txt(c, M + 74, H - 29, "·  SENTINEL PROTOTYPE PLAN", "AvMed", 7.5, MUTED, cs=1)
    c.setFillColor(BG)
    c.rect(M, 10, 520, 14, stroke=0, fill=1)
    txt(c, M, 18, "Planning document, Dec 2026. Uses only the hackathon kit plus the existing EchoStep repo. "
        "Thresholds are starting points to tune on the rig.", "AvReg", 6.6, MUTED)


# ── small vector parts ───────────────────────────────────────────────────


def module(c, x, y, w=34, h=22, col=X("#1D2B3F"), pins=3, tag=None):
    """Generic kit breakout board (black/red PCB with header pins)."""
    rrect(c, x, y, w, h, 3, fill=col)
    for i in range(pins):
        rrect(c, x - 6, y + 4 + i * (h - 8) / max(pins - 1, 1) - 1, 7, 2.2, 1, fill=X("#C9A54A"))
    if tag:
        txt(c, x + w / 2, y - 9, tag, "AvDemi", 6.2, MUTED, "c", cs=0.6)


def sonar(c, cx, cy, s=1.0, down=True):
    rrect(c, cx - 22 * s, cy - 8 * s, 44 * s, 16 * s, 3, fill=X("#2F6DB5"))
    for dx in (-11, 11):
        circ(c, cx + dx * s, cy + (-8 if down else 8) * s, 8 * s, fill=X("#C9CDD3"))
        circ(c, cx + dx * s, cy + (-8 if down else 8) * s, 5 * s, fill=X("#59606B"))


def uno(c, x, y, s=1.0):
    rrect(c, x, y, 96 * s, 70 * s, 6 * s, fill=X("#1A8C9C"))
    rrect(c, x - 6 * s, y + 42 * s, 22 * s, 18 * s, 2, fill=X("#B8BEC6"))
    rrect(c, x + 30 * s, y + 18 * s, 50 * s, 12 * s, 2, fill=INK)
    for i in range(14):
        rrect(c, x + 20 * s + i * 5 * s, y + 62 * s, 3 * s, 5 * s, 0.5, fill=INK)
    txt(c, x + 48 * s, y + 38 * s, "UNO", "AvBold", 9 * s, white_(), "c")


def white_():
    return X("#FFFFFF")


def laptop(c, x, y, w=120):
    h = w * 0.62
    rrect(c, x, y + 8, w, h, 6, fill=INK)
    grad_rrect(c, x + 5, y + 13, w - 10, h - 10, 3, X("#2B2350"), X("#4B3A8C"))
    rrect(c, x - 12, y, w + 24, 9, 3, fill=X("#B9BEC6"))
    glow(c, x + w / 2, y + 8 + h / 2, 30, VIOLET, a=0.5)
    circ(c, x + w / 2, y + 8 + h / 2, 7, fill=VIOLET)
    heart(c, x + w / 2, y + 7.5 + h / 2, 7, white_())
    circ(c, x + w / 2, y + h + 4, 1.6, fill=X("#59606B"))


def face_display(c, x, y, w=120, h=76, countdown=0.62, msg="Are you okay?"):
    rrect(c, x, y, w, h, 8, fill=X("#111827"))
    grad_rrect(c, x + 5, y + 5, w - 10, h - 10, 5, X("#1E2A4A"), X("#121A30"))
    cx, cy, r = x + 30, y + h / 2 + 4, 16
    c.saveState()
    c.setLineWidth(4)
    c.setStrokeColor(X("#33415E"))
    c.circle(cx, cy, r, stroke=1, fill=0)
    c.setStrokeColor(RED)
    c.setLineCap(1)
    c.arc(cx - r, cy - r, cx + r, cy + r, 90, -360 * countdown)
    c.restoreState()
    txt(c, cx, cy - 3, "38s", "AvBold", 8, white_(), "c")
    txt(c, x + 54, y + h - 22, msg, "AvDemi", 7.4, white_())
    rrect(c, x + 54, y + 12, (w - 66) / 2 - 2, 18, 5, fill=TEAL)
    txt(c, x + 54 + ((w - 66) / 2 - 2) / 2, y + 18, "I'M OK", "AvBold", 6.2, white_(), "c")
    rrect(c, x + 54 + (w - 66) / 2 + 2, y + 12, (w - 66) / 2 - 2, 18, 5, fill=RED)
    txt(c, x + 54 + (w - 66) * 0.75 + 2, y + 18, "HELP", "AvBold", 6.2, white_(), "c")


def tv_remote(c, x, y, s=1.0):
    rrect(c, x, y, 26 * s, 74 * s, 9 * s, fill=X("#2A2F38"))
    circ(c, x + 13 * s, y + 62 * s, 3.4 * s, fill=RED)
    for r in range(4):
        for col in range(3):
            circ(c, x + 6 * s + col * 7 * s, y + 14 * s + r * 9 * s, 2 * s, fill=X("#6B7280"))


def cane(c, x, y, s=1.0, angle=0):
    c.saveState()
    c.translate(x, y)
    c.rotate(angle)
    c.setStrokeColor(X("#8A5A3B"))
    c.setLineWidth(5 * s)
    c.setLineCap(1)
    c.line(0, 0, 0, 120 * s)
    c.arc(-16 * s, 104 * s, 16 * s, 136 * s, 0, 180)
    rrect(c, -7 * s, 50 * s, 14 * s, 18 * s, 3, fill=X("#1D2B3F"))
    c.restoreState()


# ── pages ───────────────────────────────────────────────────────────────


def cover(c):
    grad_rrect(c, 0, 0, W, H, 0, X("#0E1830"), X("#1E2F52"))
    hx, hy, hw, hh = W * 0.52, 70, W * 0.44, 400
    rrect(c, hx, hy, hw, hh, 18, fill=X("#E9EEF6"))
    c.saveState()
    p = c.beginPath(); p.roundRect(hx, hy, hw, hh, 18); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(X("#E6DCCB")); c.rect(hx, hy, hw, 70, stroke=0, fill=1)
    c.setFillColor(X("#D5DCE6")); c.rect(hx, hy + hh - 22, hw, 22, stroke=0, fill=1)
    sx, sy = hx + hw * 0.45, hy + hh - 30
    for i, r in enumerate((300, 230, 160)):
        c.setFillColor(SKY); c.setFillAlpha(0.07 + 0.03 * i)
        c.wedge(sx - r, sy - r, sx + r, sy + r, 255, 30, stroke=0, fill=1)
    c.restoreState()
    sonar(c, sx, hy + hh - 30, 1.1)
    person_lying(c, hx + hw * 0.36, hy + 72, 1.2)
    # floor thud ripples
    c.saveState(); c.setStrokeColor(AMBER); c.setLineWidth(1.4)
    for r in (16, 30, 46):
        c.setStrokeAlpha(0.8 - r / 80)
        c.ellipse(hx + hw * 0.5 - r * 2, hy + 62 - r / 4, hx + hw * 0.5 + r * 2, hy + 62 + r / 4, stroke=1, fill=0)
    c.restoreState()
    face_display(c, hx + 18, hy + hh - 132, 140, 86, msg="I heard a fall.")
    bubble(c, hx + hw - 212, hy + hh - 118, 192, "Margaret, I heard a fall. Are you hurt? Say yes or no, or press the big button.",
           fill=VIOLET, ink=white_(), tail="bl", size=8.2, who="Sentinel · on-device", whocol=X("#E3DBFF"))
    tv_remote(c, hx + hw - 60, hy + 76, 0.9)
    txt(c, hx + hw - 48, hy + 64, "TV remote = help button", "AvDemi", 6.4, MUTED, "c")
    circ(c, M + 8, H - 52, 9, fill=RED); heart(c, M + 8, H - 52.5, 9, white_())
    txt(c, M + 24, H - 56, "ECHOSTEP", "AvBold", 12, white_(), cs=2.4)
    label(c, M, H - 150, "Prototype plan · buildable today with the hackathon kit", X("#B9A8FF"), 8)
    txt(c, M, H - 196, "Sentinel", "AvBold", 46, white_())
    para(c, M, H - 226, "A room that hears a fall, asks if you're okay, and turns the things already in the house "
         "into the alarm. No wearable and no camera.", "AvReg", 13, X("#C9D3E6"), 330, 18)
    y = 168
    for k, v in (("Hardware", "Uno sensor hub · laptop or Pi 5 brain · ESP32-S3 face"),
                 ("AI", "whisper.cpp > local LLM > TTS, all on-device"),
                 ("Reuses", "EchoStep relay server, iOS caregiver app, IMU pendant"),
                 ("Demo length", "3 minutes, 4 live scenarios")):
        label(c, M, y, k, X("#8EA0C2"), 6.8)
        txt(c, M, y - 15, v, "AvDemi", 10.5, white_())
        y -= 34


INVENTORY = [
    ("Arduino Uno", "Sensor hub: reads every kit sensor at 5 V, streams JSON over USB serial.", "Use", TEAL),
    ("Arduino Nano", "Second hub for the bathroom or kitchen 'zone' (same sketch, different zone ID).", "Use", TEAL),
    ("Raspberry Pi 5 / laptop", "The brain: fusion engine, voice loop, local LLM, relay client. Laptop for demo; Pi 5 for the story.", "Use", TEAL),
    ("Raspberry Pi 3/4", "Too slow for the LLM; can run the relay server or a second room's fusion.", "Optional", AMBER),
    ("Waveshare ESP32-S3 touch", "The face: countdown ring, big I'M OK / HELP buttons, who's coming.", "Use", TEAL),
    ("Microchip PyKit ruler", "Bedside 'night stand' unit: OLED status, speaker chirp, button = I'm OK.", "Use", TEAL),
    ("Webcam", "Microphone only for voice input. Camera stays off: privacy is a feature.", "Mic only", AMBER),
]

SENSORS = [
    ("HC-SR04 ultrasonic", "Ceiling sonar: height of whatever is below. Tall then floor-level = fall.", "Core", RED),
    ("Vibration / knock", "Taped to the floor: impact 'thud' within the fall window.", "Core", RED),
    ("Sound module (mic)", "Loudness envelope spike: second thud witness.", "Core", RED),
    ("PIR motion", "Room occupied? Routine clock (no motion by 10 am).", "Core", RED),
    ("DHT11 temp/humidity", "Hypothermia clock: cold room shortens escalation time.", "Novel", VIOLET),
    ("IR receiver", "Learns the TV remote: hold the red button 3 s = help.", "Novel", VIOLET),
    ("Tilt switch", "Clipped to the cane: cane on the floor = check-in.", "Novel", VIOLET),
    ("Flame sensor", "Stove guardian: flame with an empty kitchen for 10 min.", "Hazard", AMBER),
    ("Water level sensor", "Wet bathroom floor = slip warning before the fall.", "Hazard", AMBER),
    ("Reed switch + magnet", "Fridge or front door: routine and 3 am wandering prompts.", "Hazard", AMBER),
    ("Relay module", "Switches a lamp on for a fall at night or for responders.", "Output", SKY),
    ("Active buzzer / RGB LED", "Local alarm and status when voice can't be heard.", "Output", SKY),
    ("Button / touch module", "Physical I'M OK on the hub.", "Output", SKY),
    ("Keypad · LCD1602", "Optional: caregiver PIN to silence; LCD status if no display.", "Optional", MUTED),
]


def inventory_page(c, n):
    page_bg(c, n, "What we have")
    title(c, "01 · Inventory analysis", "Everything on the two slides, mapped to a job",
          "No mmWave radar, no mic array, no LTE in the kit. The plan works around that: sonar replaces radar, fusion replaces a "
          "single 'smart' sensor, and the laptop does the AI.")
    lx, lw = M, 300
    rrect(c, lx, 52, lw, H - 152 - 52 + 20, 14, fill=PANEL)
    label(c, lx + 16, H - 152, "Boards", INK)
    y = H - 172
    for name, role, tag, col in INVENTORY:
        txt(c, lx + 16, y, name, "AvBold", 9, INK)
        chip(c, lx + lw - 16 - 50, y - 3, tag, col, size=6.4, h=13)
        y = para(c, lx + 16, y - 12, role, "AvReg", 7.8, MUTED, lw - 32, 10.4) - 9
    rx, rw = lx + lw + 16, W - M - (lx + lw + 16)
    rrect(c, rx, 52, rw, H - 152 - 52 + 20, 14, fill=PANEL)
    label(c, rx + 16, H - 152, "Sensors from the 37-in-1 kit", INK)
    colw = (rw - 48) / 2
    for i, (name, role, tag, col) in enumerate(SENSORS):
        x = rx + 16 + (i % 2) * (colw + 16)
        y = H - 174 - (i // 2) * 52
        circ(c, x + 4, y + 3, 4, fill=col)
        txt(c, x + 13, y, name, "AvBold", 8.6, INK)
        txt(c, x + colw, y, tag.upper(), "AvDemi", 6.2, col, "r", cs=1)
        para(c, x + 13, y - 12, role, "AvReg", 7.6, MUTED, colw - 13, 10)


def novelty_page(c, n):
    page_bg(c, n, "Why it's new")
    title(c, "02 · The novel idea", "Five mechanisms we did not find in any product",
          "Individually some ideas exist in research. The combination, built from a $30 kit with a local AI voice, is what we pitch. "
          "Run a prior-art search before using the word 'patent'.")
    items = [
        ("1", "Ceiling sonar drop", "A $2 HC-SR04 aimed down from the ceiling measures the height of whatever is below. Standing "
         "person ~75 cm away; on the floor ~215 cm. A tall-to-floor jump is a fall signature with no camera and no wearable.",
         "Vayyar does this with $250 radar.", RED),
        ("2", "Thud fusion", "A fall must be witnessed twice: the sonar drop plus a floor-vibration or loudness spike within 1.5 s. "
         "Two cheap, noisy sensors that agree beat one expensive one.", "Kills dropped-bag false alarms.", RED),
        ("3", "Hypothermia clock", "During a long lie, room temperature sets the countdown. Cold room (< 18 °C) halves the time "
         "before escalation. The long lie is what kills; temperature tells you how fast.", "No product we found does this.", VIOLET),
        ("4", "Everyday objects as the alarm", "The TV remote is the help button (IR learn). A cane falling over (tilt) starts a "
         "check-in. The fridge door (reed) proves the morning routine. Nothing new to wear or remember.", "Answers the '18% wear it' gap.", VIOLET),
        ("5", "Voice that talks you through it", "Local whisper.cpp > small LLM > TTS asks 'Are you hurt?', listens, reassures and "
         "stays on the line. A rule engine, not the LLM, decides when to call for help.", "ElliQ talks; it does not detect.", TEAL),
    ]
    cw = (W - 2 * M - 4 * 12) / 5
    for i, (num, head, body, proof, col) in enumerate(items):
        x = M + i * (cw + 12)
        y, h = 70, H - 150 - 70 + 10
        shadow(c, x, y, cw, h, 14, a=0.015)
        rrect(c, x, y, cw, h, 14, fill=PANEL)
        rrect(c, x, y + h - 5, cw, 5, 2.5, fill=col)
        txt(c, x + 14, y + h - 50, num, "AvBold", 34, col)
        yy = para(c, x + 14, y + h - 72, head, "AvBold", 12, INK, cw - 28, 15)
        para(c, x + 14, yy - 6, body, "AvReg", 8.4, MUTED, cw - 28, 11.6)
        rrect(c, x + 10, y + 10, cw - 20, 40, 8, fill=col, alpha=0.1)
        para(c, x + 18, y + 34, proof, "AvDemi", 7.8, col, cw - 36, 10.4)
    txt(c, M, 52, "Builds on the market research deck: gaps 1 (nobody wears it), 2 (long lie), 3 (bathroom), 6 (prevention) and 7 (local AI).",
        "AvMed", 8, MUTED)


def scene_page(c, n):
    page_bg(c, n, "The rig")
    title(c, "03 · What the judges see", "One room, one sonar, zero wearables",
          "Build a 1.2 m 'ceiling' from a camera tripod or a broom across two chairs. Everything below is in the kit.")
    x, y, w, h = M, 52, W - 2 * M, H - 150 - 52 + 6
    panel_bg(c, x, y, w, h, X("#E8EFF8"), X("#F7F4EE"))
    fy = y + 70
    c.saveState(); p = c.beginPath(); p.roundRect(x, y, w, h, 16); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(X("#E6DCCB")); c.rect(x, y, w, fy - y, stroke=0, fill=1)
    c.setFillColor(X("#D5DCE6")); c.rect(x, y + h - 24, w, 24, stroke=0, fill=1)
    sx, sy = x + w * 0.42, y + h - 34
    for i, r in enumerate((320, 250, 180)):
        c.setFillColor(SKY); c.setFillAlpha(0.06 + 0.03 * i)
        c.wedge(sx - r, sy - r, sx + r, sy + r, 254, 32, stroke=0, fill=1)
    c.restoreState()
    sonar(c, sx, sy, 1.3)
    txt(c, sx + 36, sy - 4, "HC-SR04 · ceiling sonar", "AvDemi", 7.4, INK)
    person_lying(c, sx - 60, fy + 2, 1.25)
    # floor modules
    module(c, sx + 80, fy - 34, tag="KNOCK (FLOOR)")
    c.saveState(); c.setStrokeColor(AMBER); c.setLineWidth(1.3)
    for r in (12, 24, 36):
        c.setStrokeAlpha(0.9 - r / 50)
        c.ellipse(sx + 20 - r * 1.8, fy - 6 - r / 5, sx + 20 + r * 1.8, fy - 6 + r / 5, stroke=1, fill=0)
    c.restoreState()
    # left wall: PIR + DHT + sound
    wx = x + 40
    for i, (tag, col) in enumerate((("PIR", X("#EDEDED")), ("DHT11", X("#7FB6E8")), ("SOUND", X("#B4262B")))):
        module(c, wx, fy + 200 - i * 52, 34, 22, col=X("#1D2B3F") if tag != "SOUND" else X("#B4262B"), tag=tag)
        if tag == "PIR":
            circ(c, wx + 17, fy + 211, 9, fill=X("#F4F4F4"))
    # uno hub on a side table
    tx = x + 110
    rrect(c, tx, fy + 70, 120, 8, 3, fill=X("#B07A55"))
    rrect(c, tx + 8, fy, 6, 70, 3, fill=X("#9A6846")); rrect(c, tx + 106, fy, 6, 70, 3, fill=X("#9A6846"))
    uno(c, tx + 14, fy + 80, 0.95)
    txt(c, tx + 60, fy + 160, "Uno sensor hub", "AvDemi", 7.4, INK, "c")
    # wires
    c.saveState(); c.setStrokeColor(X("#7C8797")); c.setLineWidth(0.9); c.setDash(2, 2)
    for (ax, ay) in ((sx, sy - 10), (wx + 34, fy + 211), (wx + 34, fy + 159), (wx + 34, fy + 107), (sx + 96, fy - 12)):
        c.line(tx + 60, fy + 150, ax, ay)
    c.restoreState()
    # right: laptop brain + face + lamp relay + remote + cane
    rx = x + w - 300
    rrect(c, rx, fy + 70, 200, 8, 3, fill=X("#B07A55"))
    rrect(c, rx + 8, fy, 6, 70, 3, fill=X("#9A6846")); rrect(c, rx + 186, fy, 6, 70, 3, fill=X("#9A6846"))
    laptop(c, rx + 16, fy + 78, 104)
    txt(c, rx + 68, fy + 160, "Brain: laptop or Pi 5", "AvDemi", 7.4, INK, "c")
    face_display(c, rx + 136, fy + 78, 120, 66, msg="You okay?")
    txt(c, rx + 196, fy + 152, "ESP32-S3 face", "AvDemi", 7.4, INK, "c")
    waves(c, rx + 124, fy + 130, VIOLET, start=10, ext=60)
    # lamp on relay
    lx = x + w - 24
    rrect(c, lx - 13, fy, 26, 5, 2, fill=INK)
    rrect(c, lx - 2, fy + 4, 4, 110, 2, fill=INK)
    c.saveState(); c.setFillColor(X("#F6D9A0"))
    p = c.beginPath(); p.moveTo(lx - 20, fy + 114); p.lineTo(lx + 20, fy + 114); p.lineTo(lx + 11, fy + 142); p.lineTo(lx - 11, fy + 142); p.close()
    c.drawPath(p, stroke=0, fill=1); c.restoreState()
    glow(c, lx, fy + 120, 60, AMBER, a=0.35)
    txt(c, lx, fy - 14, "LAMP ON RELAY", "AvDemi", 6.2, MUTED, "c", cs=0.6)
    tv_remote(c, sx + 150, fy + 2, 0.8)
    txt(c, sx + 160, fy - 14, "TV REMOTE (IR)", "AvDemi", 6.2, MUTED, "c", cs=0.6)
    cane(c, sx + 230, fy + 6, 0.7, angle=-78)
    txt(c, sx + 268, fy - 14, "CANE + TILT", "AvDemi", 6.2, MUTED, "c", cs=0.6)
    bubble(c, sx + 50, y + h - 120, 210, "I heard a fall, Margaret. Are you hurt? You can just say yes or no.",
           fill=VIOLET, ink=white_(), tail="tl", who="Sentinel", whocol=X("#E3DBFF"))
    notif(c, x + 18, y + h - 96, 180, "Fall · Living room", "Sonar drop + floor thud. Asking Margaret now.")


def fusion_page(c, n):
    page_bg(c, n, "Signal fusion")
    title(c, "04 · How a fall is recognized", "Two witnesses, one clock",
          "Illustrative traces of what the brain sees during a fall under the sonar. All rules are deterministic and unit-testable.")
    gx, gy, gw, gh = M, 196, 470, 248
    rrect(c, gx, gy, gw, gh, 14, fill=PANEL)
    lanes = [("Sonar distance", SKY), ("Floor knock", AMBER), ("Loudness", RED), ("PIR", TEAL)]
    lh = (gh - 50) / 4
    t0 = gx + 96
    tw = gw - 112
    for i, (nm, col) in enumerate(lanes):
        ly = gy + gh - 30 - (i + 1) * lh
        txt(c, gx + 14, ly + lh / 2 - 3, nm, "AvDemi", 7.6, INK)
        c.setStrokeColor(RULE); c.setLineWidth(0.5); c.line(t0, ly, t0 + tw, ly)
        c.saveState(); c.setStrokeColor(col); c.setLineWidth(1.6); c.setLineJoin(1)
        p = c.beginPath()
        for k in range(121):
            tt = k / 120
            xx = t0 + tt * tw
            if i == 0:
                v = 0.25 if tt < 0.42 else (0.25 + (tt - 0.42) / 0.05 * 0.6 if tt < 0.47 else 0.85)
                v += 0.02 * math.sin(k * 1.7)
            elif i in (1, 2):
                v = 0.08 + 0.03 * abs(math.sin(k * 2.3))
                if 0.46 < tt < 0.50:
                    v = 0.9 if i == 1 else 0.75
            else:
                v = 0.8 if tt < 0.47 else 0.15
            yy = ly + 4 + v * (lh - 10)
            (p.moveTo if k == 0 else p.lineTo)(xx, yy)
        c.drawPath(p, stroke=1, fill=0); c.restoreState()
    wx0, wx1 = t0 + 0.42 * tw, t0 + 0.55 * tw
    rrect(c, wx0, gy + 18, wx1 - wx0, gh - 46, 6, fill=VIOLET, alpha=0.1)
    txt(c, (wx0 + wx1) / 2, gy + 24, "1.5 s fusion window", "AvDemi", 6.8, VIOLET, "c")
    txt(c, t0 + 0.2 * tw, gy + gh - 22, "standing ~75 cm", "AvMed", 7, SKY, "c")
    txt(c, t0 + 0.8 * tw, gy + gh - 22, "on floor ~215 cm", "AvMed", 7, SKY, "c")
        # rules panel
    rx, rw = gx + gw + 16, W - M - (gx + gw + 16)
    rrect(c, rx, gy, rw, gh, 14, fill=INK)
    label(c, rx + 16, gy + gh - 24, "Deterministic rules (v0)", X("#B9A8FF"))
    rules = [
        ("FALL", "Sonar was 'tall' (< floor - 100 cm) in the last 3 s, then reads 'low' (floor - 60 to - 10 cm), AND knock or loudness spike inside 1.5 s."),
        ("SLUMP", "Tall to low with no thud, but low persists 15 s with PIR quiet: soft fall or collapse."),
        ("CANE", "Tilt switch horizontal for 5 s: ask, don't alarm."),
        ("REMOTE", "IR code for the red button held 3 s: straight to HELP."),
        ("CANCEL", "'I'm fine', I'M OK touch, PyKit button, or standing height returns."),
    ]
    y = gy + gh - 46
    for k, v in rules:
        txt(c, rx + 16, y, k, "MonoB", 8, X("#FFB3B5"))
        y = para(c, rx + 70, y, v, "AvReg", 7.9, white_(), rw - 86, 10.6) - 7
    # hypothermia clock
    hx, hw = M, W - 2 * M
    rrect(c, hx, 52, hw, 130, 14, fill=PANEL)
    label(c, hx + 16, 162, "Hypothermia clock: escalation time depends on the room", VIOLET)
    temps = [("≥ 22 °C", 90, TEAL), ("18–22 °C", 60, AMBER), ("< 18 °C", 30, RED)]
    for i, (t, s, col) in enumerate(temps):
        bx = hx + 16 + i * 150
        rrect(c, bx, 72, 136, 70, 10, fill=col, alpha=0.1)
        txt(c, bx + 12, 122, t.replace("≥", ">="), "AvDemi", 8.4, INK)
        txt(c, bx + 12, 90, f"{s} s", "AvBold", 22, col)
        txt(c, bx + 70, 92, "before\nescalating".split("\n")[0], "AvReg", 7.4, MUTED)
        txt(c, bx + 70, 82, "escalating", "AvReg", 7.4, MUTED)
    para(c, hx + 490, 140, "Why: lying on the floor for an hour or more is linked to hospital admission and death in fallers "
         "aged 90+ (BMJ 2008). A cold room makes it worse faster. DHT11 is a $1 part. Silence after a question also counts "
         "as 'no answer' and moves straight to the family call.", "AvReg", 8.4, INK, hw - 506, 11.8)


def arch_page(c, n):
    page_bg(c, n, "Architecture")
    title(c, "05 · System architecture", "Four boxes, three of them already exist",
          "New work is the Uno sketch and the 'sentinel' brain. The relay server, iOS app and pendant firmware are reused.")
    cols = [
        ("SENSE", "Arduino Uno (+ Nano)", ["HC-SR04, knock, sound, PIR", "DHT11, IR receiver, tilt", "Flame, water, reed",
                                           "Out: relay lamp, buzzer, RGB", "JSON line @ 10 Hz over USB"], TEAL, "NEW · ~150 lines C++"),
        ("THINK", "Laptop or Pi 5: sentinel brain", ["Serial reader + simulator", "Fusion rules + hypothermia clock",
                                                    "Voice loop (below)", "Event log for the demo", "Posts alerts to the relay"], VIOLET, "NEW · Python"),
        ("SHOW", "ESP32-S3 face · PyKit bedside", ["Countdown ring, I'M OK / HELP", "Polls brain /state over Wi-Fi",
                                                 "PyKit: OLED + button + chirp", "Works even if speech fails"], AMBER, "NEW · small"),
        ("REACH", "Relay server + iOS app", ["FastAPI alerts + WebSocket", "APNs push to caregiver", "Ack > 'help is coming' on face",
                                           "Add alert kind: hazard"], SKY, "EXISTS · 1 small change"),
    ]
    cw = (W - 2 * M - 3 * 22) / 4
    y0, h0 = 236, H - 150 - 236 + 10
    for i, (k, nm, items, col, tag) in enumerate(cols):
        x = M + i * (cw + 22)
        shadow(c, x, y0, cw, h0, 14, a=0.015)
        rrect(c, x, y0, cw, h0, 14, fill=PANEL)
        rrect(c, x, y0 + h0 - 5, cw, 5, 2.5, fill=col)
        label(c, x + 14, y0 + h0 - 24, k, col)
        para(c, x + 14, y0 + h0 - 42, nm, "AvBold", 10.6, INK, cw - 28, 13)
        y = y0 + h0 - 76
        for it in items:
            circ(c, x + 17, y + 3, 2.2, fill=col)
            y = para(c, x + 25, y, it, "AvReg", 8.2, INK, cw - 38, 10.8) - 5
        chip(c, x + 14, y0 + 12, tag, col, size=6.4, h=14)
        if i < 3:
            ax = x + cw + 4
            c.saveState(); c.setStrokeColor(MUTED); c.setLineWidth(1.3)
            c.line(ax, y0 + h0 / 2, ax + 13, y0 + h0 / 2)
            p = c.beginPath(); p.moveTo(ax + 13, y0 + h0 / 2 + 4); p.lineTo(ax + 18, y0 + h0 / 2); p.lineTo(ax + 13, y0 + h0 / 2 - 4); p.close()
            c.setFillColor(MUTED); c.drawPath(p, stroke=0, fill=1); c.restoreState()
    # voice loop strip
    vx, vw = M, W - 2 * M
    rrect(c, vx, 52, vw, 170, 14, fill=INK)
    label(c, vx + 16, 202, "Voice loop on the brain (everything local)", X("#B9A8FF"))
    steps = [("Webcam mic", "ffmpeg capture, 16 kHz,\nend on 1 s of silence"), ("whisper.cpp", "base.en model (already\non this Mac), ~0.3 s"),
             ("Rule check first", "help / hurt / can't /\nsilence > escalate"), ("Local LLM", "Ollama 3B model, short\nwarm replies, streamed"),
             ("TTS", "macOS say now;\nPiper on the Pi 5")]
    sw = (vw - 32 - 4 * 14) / 5
    for i, (h1, h2) in enumerate(steps):
        sx = vx + 16 + i * (sw + 14)
        col = RED if i == 2 else VIOLET
        rrect(c, sx, 82, sw, 96, 10, fill=col, alpha=0.22)
        txt(c, sx + 12, 158, h1, "AvBold", 9.6, white_())
        yy = 142
        for ln in h2.split("\n"):
            txt(c, sx + 12, yy, ln, "AvReg", 7.8, X("#C9D3E6"))
            yy -= 11
    para(c, vx + 16, 70, "Streaming feel: speak the LLM's first sentence while it writes the rest. Target under 1.5 s from end of speech to first word on the M2 Pro.",
         "AvReg", 7.8, X("#C9D3E6"), vw - 32, 10)


def wiring_page(c, n):
    page_bg(c, n, "Wiring")
    title(c, "06 · Uno pin map", "Fits on one Uno with pins to spare",
          "5 V sensors throughout. The ultrasonic, PIR and relay need 5 V; everything else is fine on 5 V or 3.3 V.")
    rows = [
        ("D2", "PIR motion", "digital in", "interrupt-free poll, 2 s hold"),
        ("D3", "Knock / vibration (floor)", "digital in, INT1", "latch pulses between reports"),
        ("D4", "DHT11", "1-wire style", "read every 5 s"),
        ("D5", "Button module", "INPUT_PULLUP", "I'M OK on the hub"),
        ("D6", "Tilt switch (cane)", "INPUT_PULLUP", "debounce 200 ms"),
        ("D7", "Relay (lamp)", "digital out", "command R1 / R0 from brain"),
        ("D8", "Active buzzer", "digital out", "command B1 / B0"),
        ("D9 / D10", "HC-SR04 trig / echo", "out / in", "median of 5 pings, 30 ms apart"),
        ("D11", "IR receiver", "digital in", "IRremote lib; learn mode"),
        ("D12", "Reed switch (fridge/door)", "INPUT_PULLUP", "edge events"),
        ("A0", "Sound module (analog)", "analog in", "peak-hold per 100 ms report"),
        ("A1", "Flame sensor (analog)", "analog in", "lower = flame"),
        ("A2", "Water level sensor", "analog in", "> 150 = wet"),
        ("A3–A5", "Spare (A4/A5 = I2C)", "—", "LCD1602 or IMU over I2C"),
    ]
    x0, w0 = M, 470
    rrect(c, x0, 52, w0, H - 150 - 52 + 12, 14, fill=PANEL)
    heads = [("PIN", 60), ("PART", 170), ("MODE", 100), ("NOTE", 140)]
    x = x0 + 16
    for h_, wcol in heads:
        label(c, x, H - 150, h_, MUTED, 6.6)
        x += wcol
    y = H - 170
    for i, r in enumerate(rows):
        if i % 2 == 0:
            rrect(c, x0 + 8, y - 6, w0 - 16, 22, 6, fill=BG)
        x = x0 + 16
        for j, (v, (h_, wcol)) in enumerate(zip(r, heads)):
            txt(c, x, y + 2, v, "MonoB" if j == 0 else ("AvDemi" if j == 1 else "AvReg"), 8 if j else 8.4, RED if j == 0 else INK)
            x += wcol
        y -= 24
    # protocol card
    px, pw = x0 + w0 + 16, W - M - (x0 + w0 + 16)
    rrect(c, px, 236, pw, H - 150 - 236 + 12, 14, fill=INK)
    label(c, px + 16, H - 150, "Serial protocol (115200 baud)", X("#B9A8FF"))
    lines = ['Uno -> brain, every 100 ms:', '{"z":"living","d":212,"pir":0,', ' "knock":1,"snd":688,"tilt":0,',
             ' "ir":"FF6897","flame":930,', ' "water":12,"t":17.0,"h":41,', ' "btn":0,"reed":0}', '',
             'brain -> Uno:', 'R1 / R0   relay lamp on/off', 'B1 / B0   buzzer', 'CAL       sample empty floor']
    y = H - 172
    for ln in lines:
        txt(c, px + 16, y, ln, "Mono", 7.6, X("#C9D3E6") if not ln.endswith(":") else X("#FFB3B5"))
        y -= 12
    rrect(c, px, 52, pw, 170, 14, fill=PANEL)
    label(c, px + 16, 202, "Mounting the sonar", RED)
    para(c, px + 16, 186, "Point straight down from 1.2–2.4 m. The beam is a ~15° cone, so it covers a circle about 60 cm wide at "
         "2.4 m: put it over the bedside or the bath mat, where falls happen. Run CAL with the zone empty to learn the floor "
         "distance. Soft clothing absorbs pings, so use the median of 5 and ignore zeros.", "AvReg", 8.2, INK, pw - 32, 11.4)


def flow_page(c, n):
    page_bg(c, n, "Conversation")
    title(c, "07 · The conversation state machine", "The LLM chooses words; the rules choose actions",
          "Every arrow below is a deterministic rule. The LLM only writes what Sentinel says inside each state.")
    states = [("IDLE", "watching", TEAL, M + 0, 350), ("SUSPECT", "fall / slump / cane /\nremote", AMBER, M + 150, 350),
              ("ASK", "'Are you hurt?'\nlisten 8 s", VIOLET, M + 300, 350), ("OK", "'Glad you're okay.\nTake it slow.'", TEAL, M + 450, 428),
              ("ESCALATE", "relay alert > family\nlamp on, buzzer", RED, M + 450, 272), ("STAY", "keep talking until\nack on the phone", VIOLET, M + 600, 272)]
    pos = {}
    for nm, sub, col, x, y in states:
        shadow(c, x, y, 112, 64, 14, a=0.02)
        rrect(c, x, y, 112, 64, 14, fill=PANEL)
        rrect(c, x, y, 5, 64, 2.5, fill=col)
        txt(c, x + 16, y + 44, nm, "AvBold", 11, col)
        yy = y + 28
        for ln in sub.split("\n"):
            txt(c, x + 16, yy, ln.replace("→", "to"), "AvReg", 7.6, MUTED)
            yy -= 10
        pos[nm] = (x, y)

    def arrow(a, b, lab, dy=0):
        ax, ay = pos[a]; bx, by = pos[b]
        x1, y1 = ax + 112, ay + 32 + dy
        x2, y2 = bx, by + 32
        c.saveState(); c.setStrokeColor(MUTED); c.setLineWidth(1.1)
        p = c.beginPath(); p.moveTo(x1, y1); p.curveTo((x1 + x2) / 2, y1, (x1 + x2) / 2, y2, x2 - 5, y2); c.drawPath(p, stroke=1, fill=0)
        q = c.beginPath(); q.moveTo(x2 - 6, y2 + 3.5); q.lineTo(x2, y2); q.lineTo(x2 - 6, y2 - 3.5); q.close()
        c.setFillColor(MUTED); c.drawPath(q, stroke=0, fill=1); c.restoreState()
        txt(c, (x1 + x2) / 2, (y1 + y2) / 2 + 6, lab, "AvDemi", 6.8, INK, "c")
    arrow("IDLE", "SUSPECT", "rule fires")
    arrow("SUSPECT", "ASK", "+2 s")
    arrow("ASK", "OK", "'fine' / I'M OK / stands up")
    arrow("ASK", "ESCALATE", "hurt · help · silence · clock")
    arrow("ESCALATE", "STAY", "always")
    # dialogue examples
    y = 252
    rrect(c, M, 52, W - 2 * M, y - 52 + 8, 14, fill=PANEL)
    label(c, M + 16, y - 10, "Sample lines (LLM-written, rule-gated)", VIOLET)
    ex = [("Fall, conscious", "I heard a fall, Margaret. Are you hurt? You can just say yes or no.", "My hip hurts.",
           "Okay. I'm calling Sarah right now. Try not to move; the lamp is on."),
          ("Cold room", "It's 16 degrees in here, so I'm not waiting long. I've called Sarah. Pull the throw off the sofa if you can.", "", ""),
          ("Stove guardian", "The stove's been on 12 minutes and the kitchen's empty. Did you mean to leave it on?", "Oh! Thank you.",
           "No problem. I'll remind you again in 5 minutes if it's still on."),
          ("Wet floor", "There's water on the bathroom floor. Careful, it's slippery. Want me to tell Sarah?", "", "")]
    cw = (W - 2 * M - 32 - 3 * 12) / 4
    for i, (h1, a, b, d) in enumerate(ex):
        x = M + 16 + i * (cw + 12)
        txt(c, x, y - 32, h1, "AvBold", 9, INK)
        yy = y - 44
        hh = bubble(c, x, yy - 52, cw, a, fill=VIOLET, ink=white_(), size=7.4, tail="bl")
        if b:
            bubble(c, x + 30, yy - 52 - 34, cw - 30, b, size=7.4, tail="br")
        if d:
            bubble(c, x, yy - 52 - 84, cw, d, fill=VIOLET, ink=white_(), size=7.4, tail="bl")


def demo_page(c, n):
    page_bg(c, n, "Demo")
    title(c, "08 · The 3-minute demo", "Four scenes, all live, no slides needed",
          "Rehearse with the sonar over a yoga mat. One teammate is 'Margaret'; the iOS app is on a second phone held up to the judges.")
    scenes = [
        ("0:00", "The hook", "Hold up a $50 Amazon pendant. 'Only 18% of owners wear these all the time. Ours has nothing to wear.'", MUTED),
        ("0:20", "The fall", "Margaret lies down under the sonar and stomps the mat. Face shows the countdown, Sentinel asks 'Are you hurt?', "
         "she says 'my hip'. Lamp clicks on, phone buzzes, judge taps 'I'm on it', Sentinel says 'Sarah is coming'.", RED),
        ("1:20", "The cold room", "Breathe on / cool the DHT11 (ice pack). The clock on the face halves from 60 s to 30 s live. Explain the long lie.", VIOLET),
        ("1:50", "The TV remote", "Hold the red button on a normal TV remote for 3 s. Straight to HELP. 'The help button she already owns.'", VIOLET),
        ("2:15", "The stove", "Lighter near the flame sensor, walk out of PIR range. Sentinel: 'Did you mean to leave the stove on?' Prevention, not just alerting.", AMBER),
        ("2:40", "The close", "'Private: no camera, no cloud audio. $30 of parts. It talks you through the worst minute of your life.'", TEAL),
    ]
    y = H - 160
    for t, h1, body, col in scenes:
        rrect(c, M, y - 46, W - 2 * M - 250, 54, 12, fill=PANEL)
        rrect(c, M, y - 46, 5, 54, 2.5, fill=col)
        txt(c, M + 16, y - 10, t, "MonoB", 10, col)
        txt(c, M + 64, y - 10, h1, "AvBold", 10, INK)
        para(c, M + 64, y - 24, body, "AvReg", 8, MUTED, W - 2 * M - 250 - 80, 10.6)
        y -= 62
    rx = W - M - 236
    rrect(c, rx, 52, 236, H - 160 - 52 + 8, 14, fill=INK)
    label(c, rx + 16, H - 172, "Demo-day fallbacks", X("#FFB3B5"))
    fb = [("Venue too loud for ASR", "Face buttons and the PyKit button are first-class answers."),
          ("Wi-Fi down", "Brain, LLM and ASR are local; relay runs on the laptop too."),
          ("Sonar jitter", "Median filter + 'tall then low' rule; recalibrate with CAL."),
          ("LLM slow or odd", "Rules pick the action; templated lines if the LLM times out at 2 s."),
          ("Uno unplugged", "Brain has --sim mode: keys f, c, r, s, w trigger scenes.")]
    yy = H - 192
    for k, v in fb:
        txt(c, rx + 16, yy, k, "AvDemi", 8.6, white_())
        yy = para(c, rx + 16, yy - 12, v, "AvReg", 7.8, X("#C9D3E6"), 204, 10.4) - 10


def plan_page(c, n):
    page_bg(c, n, "Build plan")
    title(c, "09 · Build plan and owners", "One day, four people, in this order",
          "Hours are estimates for a hackathon day. Each block ends with something demoable so a slip never leaves you with nothing.")
    blocks = [
        ("A · Hardware", TEAL, [("0–2 h", "Uno sketch: sonar median, PIR, knock latch, sound peak, JSON out"),
                                ("2–4 h", "Add DHT11, IR learn, tilt, flame, water, reed; relay + buzzer commands"),
                                ("4–6 h", "Build the ceiling rig; CAL; tune thresholds with 20 test drops")]),
        ("B · Brain", VIOLET, [("0–2 h", "Serial reader + --sim; fusion rules with unit tests"),
                               ("2–4 h", "Hypothermia clock, hazard rules, relay client (reuse device/client.py)"),
                               ("4–6 h", "Event log + /state endpoint for the face")]),
        ("C · Voice", RED, [("0–2 h", "ffmpeg capture > whisper.cpp base.en > text; say for TTS"),
                            ("2–4 h", "Keyword rules first, Ollama 3B second, sentence-streamed TTS"),
                            ("4–6 h", "Prompt for warm, short, older-adult-friendly speech; 2 s timeout fallback")]),
        ("D · Face + app", AMBER, [("0–2 h", "ESP32-S3: Wi-Fi, poll /state, draw ring + 2 buttons"),
                                   ("2–4 h", "Server + iOS: add 'hazard' alert kind; ack > 'help is coming'"),
                                   ("4–6 h", "PyKit bedside button; pitch rehearsal x3")]),
    ]
    cw = (W - 2 * M - 3 * 12) / 4
    for i, (h1, col, items) in enumerate(blocks):
        x = M + i * (cw + 12)
        y0, hh = 200, H - 150 - 200 + 10
        shadow(c, x, y0, cw, hh, 14, a=0.015)
        rrect(c, x, y0, cw, hh, 14, fill=PANEL)
        rrect(c, x, y0 + hh - 5, cw, 5, 2.5, fill=col)
        txt(c, x + 14, y0 + hh - 28, h1, "AvBold", 11.4, INK)
        y = y0 + hh - 52
        for t, d in items:
            txt(c, x + 14, y, t, "MonoB", 8, col)
            y = para(c, x + 14, y - 12, d, "AvReg", 8.2, INK, cw - 28, 11) - 10
    rrect(c, M, 52, W - 2 * M, 134, 14, fill=INK)
    label(c, M + 16, 166, "Definition of done for the prototype", X("#B9A8FF"))
    dod = ["10/10 deliberate falls on the mat detected; 0 alarms from dropping a bag or sitting down",
           "Voice answer to 'Are you hurt?' heard and acted on in under 3 s, on the venue's noise",
           "Phone push within 5 s of escalation; ack plays 'help is coming' in the room",
           "Cold-room clock, TV-remote help and stove guardian each demo cleanly twice in a row",
           "Everything runs with Wi-Fi off except the push to the phone"]
    y = 146
    for d in dod:
        rrect(c, M + 16, y - 1, 8, 8, 2, stroke=X("#B9A8FF"), lw=1.2)
        y = para(c, M + 32, y, d, "AvReg", 8.6, white_(), W - 2 * M - 48, 11.4) - 6


def next_page(c, n):
    page_bg(c, n, "Beyond the hackathon")
    title(c, "10 · From kit to product", "Every kit part has a production twin",
          "The prototype proves the behavior. These swaps turn it into the Halo / Core / Charm system from the market deck.")
    rows = [("HC-SR04 ceiling sonar", "60 GHz mmWave fall module", "Whole room, through blankets; same drop logic"),
            ("Knock + sound modules", "MEMS mic array on the Halo", "Thud detection and voice in one part"),
            ("Uno over USB", "ESP32-S3 per room over Wi-Fi", "Already in the repo's esp32/ firmware family"),
            ("Laptop brain", "Core hub: Jetson-class or Pi 5 + NPU", "Same Python, same rules, same voice loop"),
            ("TV remote IR learn", "Charm pendant (BLE) + any remote", "Keep the remote as a free extra help button"),
            ("DHT11", "Thermistor in every Halo", "Hypothermia clock becomes standard"),
            ("ESP32-S3 touch face", "Core's top button + phone app", "Big physical button stays for non-talkers")]
    y = H - 160
    for a, b, d in rows:
        rrect(c, M, y - 36, W - 2 * M, 44, 10, fill=PANEL)
        txt(c, M + 16, y - 18, a, "AvDemi", 9.2, INK)
        txt(c, M + 214, y - 18, "to", "AvDemi", 8, MUTED)
        txt(c, M + 236, y - 18, b, "AvBold", 9.2, VIOLET)
        txt(c, M + 480, y - 18, d, "AvReg", 8.2, MUTED)
        y -= 52


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("EchoStep Sentinel: Prototype Plan")
    c.setAuthor("EchoStep")
    cover(c); c.showPage()
    n = 2
    for fn in (inventory_page, novelty_page, scene_page, fusion_page, arch_page, wiring_page, flow_page,
               demo_page, plan_page, next_page):
        fn(c, n); c.showPage(); n += 1
    c.save()
    print(f"wrote {OUT} ({n - 1} pages)")


if __name__ == "__main__":
    main()

"""Build docs/Lifeline-Final-Demo-Plan.pdf: the final demo and pitch plan for EchoStep
(ESP32 shoe pod + relay + iPhone app), with run of show, stage layout, script and backups.

Run: python3 docs/build_demo_pdf.py   (needs reportlab; uses macOS system fonts)
"""
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "Lifeline-Final-Demo-Plan.pdf"
W, H = landscape(letter)
M = 40
TOTAL = 12

SYS, SUP = "/System/Library/Fonts/", "/System/Library/Fonts/Supplemental/"
for name, (path, idx) in {
    "Gill": (SUP + "GillSans.ttc", 0), "GillSB": (SUP + "GillSans.ttc", 4), "GillB": (SUP + "GillSans.ttc", 1),
    "GillI": (SUP + "GillSans.ttc", 2), "Rnd": (SYS + "SFNSRounded.ttf", 0), "Mono": (SYS + "Menlo.ttc", 0),
}.items():
    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=idx) if path.endswith(".ttc") else TTFont(name, path))

X = HexColor
BG, INK, MUTED, RULE, PANEL = X("#F3F2F9"), X("#2B2D5C"), X("#6E6F8F"), X("#DCDAEB"), X("#FFFFFF")
PURPLE, AMBER, TEAL, SOFT = X("#7A66C7"), X("#E8A317"), X("#2E8C80"), X("#E9E6F6")


# ── helpers ─────────────────────────────────────────────────────────────
def text(c, x, y, s, font, size, col, anchor="l", space=0):
    w = pdfmetrics.stringWidth(s, font, size) + space * max(len(s) - 1, 0)
    x = x - w / 2 if anchor == "c" else x - w if anchor == "r" else x
    c.saveState()
    t = c.beginText(x, y)
    t.setFont(font, size)
    t.setCharSpace(space)
    t.setFillColor(col)
    t.textLine(s)
    c.drawText(t)
    c.restoreState()
    return w


def para(c, x, y, s, font, size, col, w, lead=None):
    """Draw wrapped text from baseline y downward; return the y below the last line."""
    lead = lead or size * 1.34
    for line in simpleSplit(s, font, size, w):
        text(c, x, y, line, font, size, col)
        y -= lead
    return y


def label(c, x, y, s, col=PURPLE, size=8.5):
    text(c, x, y, s.upper(), "Rnd", size, col, space=1.4)


def card(c, x, y, w, h, fill=PANEL, stroke=RULE, r=10):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
        c.setLineWidth(0.8)
    c.roundRect(x, y, w, h, r, stroke=1 if stroke else 0, fill=1)


def pill(c, x, y, s, fill, col=white, size=8):
    w = pdfmetrics.stringWidth(s, "GillSB", size) + 14
    c.setFillColor(fill)
    c.roundRect(x, y - 4, w, size + 8, (size + 8) / 2, stroke=0, fill=1)
    text(c, x + 7, y, s, "GillSB", size, col)
    return w


def bullets(c, x, y, items, w, size=10.5, col=INK, dot=PURPLE, gap=4):
    for it in items:
        c.setFillColor(dot)
        c.circle(x + 3, y + size * 0.3, 2.2, stroke=0, fill=1)
        y = para(c, x + 12, y, it, "Gill", size, col, w - 12) - gap
    return y


def page(c, n, kicker, title, sub=None):
    c.setFillColor(BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    label(c, M, H - M - 4, kicker)
    text(c, M, H - M - 34, title, "GillSB", 26, INK)
    if sub:
        para(c, M, H - M - 54, sub, "Gill", 11.5, MUTED, W - 2 * M)
    c.setStrokeColor(RULE)
    c.setLineWidth(0.8)
    c.line(M, 30, W - M, 30)
    text(c, M, 18, "EchoStep by Lifeline  \u00b7  Final demo plan", "Gill", 8.5, MUTED)
    text(c, W - M, 18, f"{n} / {TOTAL}", "Gill", 8.5, MUTED, anchor="r")


# ── pages ───────────────────────────────────────────────────────────────
def p_cover(c):
    c.setFillColor(INK)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    label(c, M + 10, H - 80, "Final demo  \u00b7  pitch plan", X("#B9AEE8"), 10)
    text(c, M + 10, H - 150, "EchoStep", "GillSB", 64, white)
    text(c, M + 10, H - 186, "The shoe that maps your home and catches the trip before the fall.", "Gill", 19, X("#D9D4F2"))
    para(c, M + 10, H - 226,
         "A live, walk-around demo of the product we built: an ESP32 sensor pod clipped to a shoe, a relay that turns "
         "every step into a 3D map of the room, and an iPhone app that warns before a trip hazard and lets a caregiver "
         "answer an SOS in seconds.", "Gill", 12.5, X("#C9C5E3"), 470)
    # at-a-glance strip
    y0 = 92
    facts = [("5 min", "pitch + live demo"), ("3 min", "of it is walking"), ("4", "wow moments"),
             ("2", "fallbacks per beat"), ("0", "slides during the walk")]
    bw = (W - 2 * M - 20 - 4 * 12) / 5
    for i, (big, small) in enumerate(facts):
        x = M + 10 + i * (bw + 12)
        card(c, x, y0, bw, 70, fill=X("#363971"), stroke=None)
        text(c, x + 14, y0 + 36, big, "GillSB", 26, AMBER if i == 2 else white)
        text(c, x + 14, y0 + 16, small, "Gill", 10.5, X("#C9C5E3"))
    # shoe glyph
    sx, sy = W - 260, 205
    c.setFillColor(X("#4A4D8C"))
    c.roundRect(sx, sy, 190, 46, 22, stroke=0, fill=1)
    c.roundRect(sx + 10, sy + 30, 90, 60, 26, stroke=0, fill=1)
    c.setFillColor(PURPLE)
    c.roundRect(sx + 150, sy + 14, 34, 22, 5, stroke=0, fill=1)
    c.setStrokeColor(AMBER)
    c.setLineWidth(2)
    for k in range(3):
        r = 22 + k * 16
        c.arc(sx + 186 - r, sy + 25 - r, sx + 186 + r, sy + 25 + r, -35, 70)
    text(c, sx + 167, sy - 18, "sonar + IMU pod", "Rnd", 8, X("#B9AEE8"), anchor="c")


def p_story(c):
    page(c, 2, "01  \u00b7  The story", "One idea, told in three beats",
         "Judges remember one sentence. Ours: falls are the problem; most start with a trip; EchoStep sees the trip first.")
    cols = [
        ("Hook", AMBER, "\u201cEvery 11 seconds an older adult is treated for a fall.\u201d",
         ["Open on a person, not the tech: \u201cThis is my grandmother\u2019s hallway.\u201d",
          "Pendants call for help after the fall. Nobody warns before it.",
          "Verify the statistic and cite the source on the final slide (CDC / NCOA)."]),
        ("Product", PURPLE, "A sensor pod on the shoe, a map on the phone.",
         ["Each step the sonar sweeps the room; the relay stitches it into a 3D map.",
          "An obstacle 0.2\u20130.9 m ahead buzzes the shoe twice and shows a banner.",
          "Save the room as \u201cnormal\u201d; anything new is flagged as a new object.",
          "Hold the button: SOS reaches the caregiver\u2019s phone, they tap I\u2019m on it."]),
        ("Why us, why now", TEAL, "Built, working, on a real shoe, today.",
         ["Shown live, not a mock-up: ESP32 + HC-SR04 + IMU, FastAPI relay, SwiftUI app.",
          "No cameras in the home: sonar keeps the room private.",
          "Next: battery build, smaller pod, trial with a senior-living partner."]),
    ]
    cw = (W - 2 * M - 2 * 16) / 3
    for i, (head, col, line, pts) in enumerate(cols):
        x = M + i * (cw + 16)
        card(c, x, 60, cw, 360)
        c.setFillColor(col)
        c.roundRect(x, 412, cw, 8, 4, stroke=0, fill=1)
        label(c, x + 18, 388, f"Beat {i + 1}", col)
        text(c, x + 18, 364, head, "GillSB", 20, INK)
        y = para(c, x + 18, 340, line, "GillI", 13, INK, cw - 36, 17) - 10
        bullets(c, x + 18, y, pts, cw - 36)


def p_runshow(c):
    page(c, 3, "02  \u00b7  Run of show", "Five minutes, second by second",
         "Presenter A talks, Walker B wears the shoe, Operator C drives the laptop and mirrors the iPhone to the projector.")
    rows = [
        ("0:00", "0:30", "Hook", "Title slide, then a photo of a cluttered hallway", "A tells the grandmother story; one statistic."),
        ("0:30", "1:00", "Meet the shoe", "Close-up of the pod on the shoe (doc camera or phone)", "A: sonar on the toe, IMU in the pod, ESP32, buzzer."),
        ("1:00", "2:00", "Map the room", "iPhone Map tab mirrored: point cloud and path grow live", "B walks one lap round the demo table. A narrates each step."),
        ("2:00", "2:20", "Save normal", "Tap the pin: baseline saved", "A: \u201cThis is how the room should look.\u201d"),
        ("2:20", "3:10", "Something changed", "Laundry basket placed; NEW hazard appears in the list", "C drops a basket on the path. B walks; the shoe buzzes twice, banner shows Trip warning."),
        ("3:10", "4:00", "Help, fast", "Alerts tab: SOS card with haptic; I\u2019m on it", "B holds the button 1 s, countdown beeps; A taps I\u2019m on it, shoe plays the chime."),
        ("4:00", "4:30", "Your walk, scored", "Gait card: speed, cadence, stride, fall-risk band", "A: same walk, now a health reading. C flashes the Studio 100 Hz trace for 5 s."),
        ("4:30", "5:00", "Ask", "Closing slide: what\u2019s next, team, ask", "A ends on the one sentence. Then Q&A."),
    ]
    xs = [M, M + 58, M + 180, M + 410, W - M]
    hy = 438
    for j, h in enumerate(["Time", "Beat", "On screen", "What happens / who"]):
        label(c, xs[j] + (8 if j else 0), hy, h, MUTED)
    y = hy - 12
    rh = 46
    for i, (t0, t1, beat, screen, who) in enumerate(rows):
        y -= rh
        wow = beat in ("Map the room", "Something changed", "Help, fast", "Save normal", "Your walk, scored")
        card(c, M, y, W - 2 * M, rh - 6, fill=SOFT if wow else PANEL, r=8)
        text(c, xs[0] + 10, y + 22, t0, "GillSB", 12, INK)
        text(c, xs[0] + 10, y + 9, f"to {t1}", "Gill", 8.5, MUTED)
        text(c, xs[1] + 8, y + 16, beat, "GillSB", 12.5, PURPLE if wow else INK)
        para(c, xs[2] + 8, y + 22, screen, "Gill", 10, INK, xs[3] - xs[2] - 18, 12)
        para(c, xs[3] + 8, y + 22, who, "Gill", 10, INK, xs[4] - xs[3] - 18, 12)
    text(c, M, 42, "Shaded rows are the live wow moments. Practise them until each lands on time; trim the hook first if running long.",
         "GillI", 9.5, MUTED)


def p_stage(c):
    page(c, 4, "03  \u00b7  Stage and route", "Where we walk, where the basket goes")
    # room
    rx, ry, rw, rh = M, 60, 470, 370
    card(c, rx, ry, rw, rh, fill=PANEL)
    label(c, rx + 14, ry + rh - 20, "Demo floor  (about 4 \u00d7 3 m)", MUTED)
    # table
    tx, ty, tw, th = rx + 160, ry + 130, 150, 90
    c.setFillColor(SOFT)
    c.setStrokeColor(PURPLE)
    c.roundRect(tx, ty, tw, th, 8, stroke=1, fill=1)
    text(c, tx + tw / 2, ty + th / 2 - 4, "Demo table", "GillSB", 12, INK, anchor="c")
    # loop path
    c.setStrokeColor(TEAL)
    c.setLineWidth(2.2)
    c.setDash(6, 5)
    c.roundRect(tx - 60, ty - 60, tw + 120, th + 120, 40, stroke=1, fill=0)
    c.setDash()
    text(c, tx - 60, ty + th + 70, "Lap path (clockwise)", "Gill", 9.5, TEAL)
    # start
    c.setFillColor(TEAL)
    c.circle(tx - 60, ty + th / 2, 7, stroke=0, fill=1)
    text(c, tx - 74, ty + th / 2 - 3, "Start", "GillSB", 9.5, TEAL, anchor="r")
    # basket
    bx, by = tx + tw / 2 - 18, ty - 75
    c.setFillColor(AMBER)
    c.roundRect(bx, by, 36, 28, 4, stroke=0, fill=1)
    text(c, bx + 18, by + 36, "Basket drops here at 2:20", "GillSB", 9.5, X("#9A6A0A"), anchor="c")
    # audience + projector
    c.setFillColor(MUTED)
    for k in range(7):
        c.circle(rx + 60 + k * 58, ry + 22, 6, stroke=0, fill=1)
    text(c, rx + rw / 2, ry + 36, "Audience / judges", "Gill", 9, MUTED, anchor="c")
    c.setFillColor(INK)
    c.rect(rx + 120, ry + rh - 40, 230, 8, stroke=0, fill=1)
    text(c, rx + 235, ry + rh - 54, "Screen: iPhone mirrored + Studio", "Gill", 9, INK, anchor="c")
    # operator
    c.setFillColor(PURPLE)
    c.roundRect(rx + rw - 90, ry + 150, 60, 34, 6, stroke=0, fill=1)
    text(c, rx + rw - 60, ry + 163, "C: laptop", "GillSB", 9, white, anchor="c")
    # right column notes
    x = rx + rw + 24
    w = W - M - x
    label(c, x, 420, "Rules for the walk")
    bullets(c, x, 398, [
        "Walk the same lap in every rehearsal. The map looks best on one clean loop, at a slow, even pace.",
        "Start each walk standing still for 2 s: the relay needs a clean foot-flat to zero the stride.",
        "The walk path stays clear of the audience so judges never block the sonar.",
        "Basket goes square on the path, 1 m past the corner, so the 0.2\u20130.9 m warning fires mid-stride.",
        "Phone faces the audience for the haptic and banner only after the shoe buzzes.",
        "Hard floor and a table with straight edges map best; avoid soft drapes and glass.",
    ], w, size=10.5)
    card(c, x, 46, w, 112, fill=SOFT, stroke=None)
    label(c, x + 14, 140, "Props", PURPLE)
    para(c, x + 14, 122, "Shoe with pod and power bank \u00b7 laundry basket (hard sides) \u00b7 table \u00b7 spare shoe pod \u00b7 "
         "USB-C cable for the bridge \u00b7 phone tripod or doc camera \u00b7 HDMI + Lightning/USB-C adapter",
         "Gill", 10, INK, w - 28, 13)


def p_features(c):
    page(c, 5, "04  \u00b7  Feature beats", "What each feature proves, and how the audience sees it",
         "Every feature on stage must be visible from the back row. If it can\u2019t be seen, say it on a slide instead.")
    feats = [
        ("Live 3D map", "Map tab", "The room appears as you walk, point by point.", "Real sensor data, no pre-built map.", PURPLE),
        ("Trip warning", "Shoe buzz + banner", "Two buzzes and an amber banner before the basket.", "It acts before the fall, the core claim.", AMBER),
        ("New object", "Hazards list, NEW tag", "Basket flagged as new against the saved baseline.", "It knows what normal looks like.", AMBER),
        ("SOS + countdown", "Shoe beeps, Alerts tab", "Hold 1 s, 15 s countdown, alert on the phone.", "Help still works if a fall happens.", TEAL),
        ("I\u2019m on it", "Phone tap, shoe chime", "Caregiver taps; the shoe plays help is coming.", "Two-way loop, the wearer is reassured.", TEAL),
        ("Research Studio", "Laptop web page", "100 Hz IMU traces and a QC panel, live.", "Real engineering depth; data for future ML.", MUTED),
    ]
    cw, ch = (W - 2 * M - 2 * 14) / 3, 172
    for i, (name, where, see, proves, col) in enumerate(feats):
        x = M + (i % 3) * (cw + 14)
        y = 250 - (i // 3) * (ch + 14)
        card(c, x, y, cw, ch)
        c.setFillColor(col)
        c.circle(x + 24, y + ch - 26, 8, stroke=0, fill=1)
        text(c, x + 40, y + ch - 31, name, "GillSB", 15, INK)
        label(c, x + 18, y + ch - 56, where, MUTED, 8)
        para(c, x + 18, y + ch - 78, see, "Gill", 11, INK, cw - 36)
        c.setStrokeColor(RULE)
        c.line(x + 18, y + 62, x + cw - 18, y + 62)
        label(c, x + 18, y + 46, "Proves", PURPLE, 8)
        para(c, x + 18, y + 30, proves, "GillI", 11, INK, cw - 36)
    text(c, M, 42, "Say it, don\u2019t demo it: APNs push and the battery build. Shoe-mode fall check: see the new wow moments page.",
         "GillI", 9.5, MUTED)


def p_brainstorm(c):
    page(c, 6, "05  \u00b7  Brainstorm", "Ideas for the demo, ranked",
         "Picked: the three marked In. The rest are optional extras if rehearsal time allows.")
    ideas = [
        ("In", TEAL, "Before / after the basket", "Save the room, add a basket, walk again. The NEW tag is the clearest proof that it understands the room."),
        ("In", TEAL, "Judge holds the phone", "Hand the iPhone to a judge before the SOS. The haptic in their hand beats any slide."),
        ("In", TEAL, "Split screen", "Projector shows the iPhone map and the shoe camera side by side, so step and map line up."),
        ("Maybe", AMBER, "Judge wears the shoe", "Strongest moment if it works; risky because of shoe size and pace. Bring a clip-on pod as plan B."),
        ("Maybe", AMBER, "Blindfold lap", "Walker closes eyes and follows the buzz. Dramatic; only if the warning is rock solid in rehearsal."),
        ("Maybe", AMBER, "Caregiver role-play", "A second teammate plays the daughter at the back of the room and answers the SOS."),
        ("Cut", MUTED, "Real fall on stage", "Unsafe, and fall detection is off in shoe mode by design. Explain it instead."),
        ("Cut", MUTED, "Whole-house map", "Too slow for five minutes. Show a pre-recorded map of a full apartment as a still."),
    ]
    cw = (W - 2 * M - 14) / 2
    for i, (tag, col, name, why) in enumerate(ideas):
        x = M + (i % 2) * (cw + 14)
        y = 362 - (i // 2) * 76
        card(c, x, y, cw, 66, fill=PANEL if tag != "Cut" else X("#F7F6FB"))
        pill(c, x + 14, y + 42, tag, col)
        text(c, x + 72, y + 42, name, "GillSB", 13.5, INK if tag != "Cut" else MUTED)
        para(c, x + 14, y + 22, why, "Gill", 10, INK if tag != "Cut" else MUTED, cw - 28, 12.5)


def p_script(c):
    page(c, 7, "06  \u00b7  Script", "Lines to say, word for word",
         "Short sentences, said slowly. Pause after each wow moment and let the room react.")
    lines = [
        ("A  0:00", "This is my grandmother\u2019s hallway. Last winter she tripped on a laundry basket. Her pendant called for help, after she was on the floor."),
        ("A  0:30", "We asked a different question: what if her shoe could see the basket first? Meet EchoStep."),
        ("A  1:00", "B is wearing it now. Every step, sonar on the toe sweeps the room. Watch the screen: that is the table, drawn live."),
        ("A  2:00", "We save this as normal. EchoStep now knows how this room should look."),
        ("A  2:20", "Now life happens. Someone leaves a basket on the floor\u2026 [shoe buzzes] That buzz is the warning. And the app marks it as new."),
        ("A  3:10", "If a fall still happens, B holds one button. [beeps] The family\u2019s phone lights up. One tap: I\u2019m on it. And B hears that help is coming."),
        ("A  4:00", "And every step is also a health reading. Walking speed is one of the best predictors of falls. B walks at 0.9 metres a second, so the app says moderate risk, and tells the family why."),
        ("A  4:30", "Pendants answer the fall. EchoStep sees the trip first. Our next step is a pilot in senior living. Thank you."),
    ]
    y = 432
    for who, s in lines:
        text(c, M, y, who, "Rnd", 9.5, PURPLE)
        y = para(c, M + 80, y, s, "Gill", 13.5, INK, W - 2 * M - 80, 17.5) - 14
    card(c, M, 42, W - 2 * M, 34, fill=SOFT, stroke=None)
    para(c, M + 14, 55, "Story check: the grandmother anecdote must be true for someone on the team, or reword it as \u201cpicture an older adult\u2026\u201d.",
         "GillI", 10.5, INK, W - 2 * M - 28)


def p_risks(c):
    page(c, 8, "07  \u00b7  Risks and backups", "If it breaks on stage, the show goes on",
         "Each live beat has a fallback C can switch to in under 10 seconds, without saying \u201cuh oh\u201d.")
    rows = [
        ("Venue Wi-Fi blocks the ESP32", "Phone hotspot for laptop + ESP32; or USB tether: make bridge (shoe stays on a cable, walk a shorter lap)."),
        ("Map looks messy / drifts", "Reset map before going on; stand still 2 s at start. Fallback: Demo walk button, the simulated lap with the basket built in."),
        ("Trip warning doesn\u2019t fire", "Walker slows near the basket and points the toe at it. Fallback: show the NEW tag and hazard list, narrate the buzz."),
        ("Phone not getting alerts", "Alerts use the WebSocket, not APNs; check Settings > Relay server and Reconnect. Fallback: show the alert on the API docs page."),
        ("Cloudflare tunnel URL changed", "Use the laptop\u2019s LAN IP on the hotspot instead; RELAY.md is updated with any new link."),
        ("Pod battery / loose wire", "Full power bank, spare pod flashed and tested, wires hot-glued at the headers."),
        ("Phone voice not heard", "Phone volume up, ringer on, held near the mic. Settings > Voice toggle must be on. The banner still shows the same words."),
        ("Everything fails", "90 s screen recording of a perfect rehearsal, queued in a second tab. Say: \u201cHere it is from this morning.\u201d"),
    ]
    y = 432
    for risk, fix in rows:
        card(c, M, y - 44, W - 2 * M, 46, r=8)
        c.setFillColor(AMBER)
        c.roundRect(M, y - 44, 6, 48, 3, stroke=0, fill=1)
        para(c, M + 18, y - 16, risk, "GillSB", 12, INK, 220, 14)
        para(c, M + 260, y - 16, fix, "Gill", 10.5, INK, W - 2 * M - 280, 13)
        y -= 50


def p_prep(c):
    page(c, 9, "08  \u00b7  Prep and Q&A", "Checklist, roles and the questions we will get")
    cw = (W - 2 * M - 2 * 16) / 3
    blocks = [
        ("Before demo day", [
            "Three full timed rehearsals in a room like the venue.",
            "Record the perfect run as the backup video.",
            "Flash and test the spare pod; label both.",
            "Hot-glue headers; tape the pod to the shoe.",
            "Verify the falls statistic and its source.",
        ]),
        ("30 minutes before", [
            "Relay up (make server), /health is green.",
            "iPhone: Settings > Relay server, Reconnect.",
            "Devices tab shows the pod online.",
            "Reset map; do not save a baseline yet.",
            "Studio open in tab 2, backup video in tab 3.",
            "Phone on Do Not Disturb, brightness up, mirroring on.",
        ]),
        ("Roles", [
            "A, presenter: story, script, hands the phone to a judge.",
            "B, walker: wears the shoe, owns the lap and the SOS button.",
            "C, operator: laptop, mirroring, basket drop, fallbacks.",
            "Everyone: one Q&A topic each (see right).",
        ]),
    ]
    for i, (head, pts) in enumerate(blocks[:2]):
        x = M + i * (cw + 16)
        card(c, x, 60, cw, 380)
        label(c, x + 18, 414, head)
        bullets(c, x + 18, 390, pts, cw - 36, size=10.5, gap=6)
    x = M + 2 * (cw + 16)
    card(c, x, 272, cw, 168)
    label(c, x + 18, 414, blocks[2][0])
    bullets(c, x + 18, 390, blocks[2][1], cw - 36, size=10, gap=4)
    card(c, x, 46, cw, 214, fill=SOFT, stroke=None)
    label(c, x + 18, 238, "Likely questions")
    bullets(c, x + 18, 216, [
        "Privacy? Sonar only, no camera; data stays on our relay.",
        "Battery? Demo on USB bank; LiPo + boost build is designed.",
        "Accuracy? Stride via ZUPT, 5 cm voxels; show the QC panel.",
        "Medical device? No, a prototype; real emergencies call 911.",
    ], cw - 36, size=9.5, gap=3)


def p_wow(c):
    page(c, 10, "09  \u00b7  New wow moments", "Built since the first plan, ready to show",
         "Each one answers a question judges will ask. All four run on the live shoe; the trip-and-stop also runs from the demo walk.")
    items = [
        ("The phone speaks", AMBER, "Trip warning, out loud",
         "When the shoe buzzes, the phone calmly says \u201cCareful: something new on the floor, about 60 cm ahead.\u201d No need to look at a screen.",
         "Settings > Voice > Speak trip warnings (on by default)."),
        ("Your walk, scored", PURPLE, "Gait card on the Map tab",
         "Walking speed, cadence, stride length and stride rhythm, live, plus a fall-risk band with the reasons in plain words.",
         "Bands from published cut-offs: speed under 0.8 m/s, rhythm variation over 4 %. A screening sign, not a diagnosis."),
        ("Trip, then stillness", TEAL, "Shoe-mode fall check",
         "A stumble is a jolt in mid-swing plus a stride cut short. If no steps follow for 30 s, the caregiver gets a fall alert, with no button pressed.",
         "Fallback: POST /sonar/echostep-demo/demo?stumble=true; the alert lands about 30 s after the walk ends."),
        ("Warned count", MUTED, "Proof it\u2019s working",
         "The gait card counts the trip warnings given. \u201cThree warnings today\u201d is the line a family remembers.",
         "Optional: let a judge walk one lap and read their own gait card."),
    ]
    cw = (W - 2 * M - 14) / 2
    for i, (tag, col, name, what, how) in enumerate(items):
        x = M + (i % 2) * (cw + 14)
        y = 252 - (i // 2) * 186
        card(c, x, y, cw, 174)
        c.setFillColor(col)
        c.roundRect(x, y + 166, cw, 8, 4, stroke=0, fill=1)
        label(c, x + 18, y + 144, tag, col if col != MUTED else PURPLE)
        text(c, x + 18, y + 120, name, "GillSB", 17, INK)
        yy = para(c, x + 18, y + 98, what, "Gill", 11.5, INK, cw - 36, 15)
        para(c, x + 18, min(yy - 4, y + 40), how, "GillI", 10, MUTED, cw - 36, 13)


def p_hard(c):
    page(c, 11, "10  \u00b7  Hard questions", "The five questions meant to sink us, and our answers",
         "Answer in one breath, then point at something on screen. Never argue; agree with the worry, then show the proof.")
    qs = [
        ("\u201cIsn\u2019t this a parking sensor glued to a shoe? My phone has LiDAR.\u201d",
         "The phone sits in a pocket; the shoe is at floor level, where trips start, every step, hands free. No camera ever enters the home. And it remembers what normal looks like.",
         "New-object tag on the basket"),
        ("\u201cDead reckoning drifts. Your map is garbage after a minute.\u201d",
         "Every foot-flat resets velocity to zero (ZUPT), so error can\u2019t pile up. In our tests four laps close within 15 cm with under 5 % distance error. Multi-room re-anchoring is next.",
         "Path line returns to start"),
        ("\u201cA buzz in a shoe will startle an 80-year-old into falling.\u201d",
         "Two short pulses a full stride (up to 0.9 m) early, plus calm spoken words on the phone. The whole design is seizure-safe: nothing flashes, no alarms. Testing with older adults is step one.",
         "The phone speaking"),
        ("\u201cFall detection is off in shoe mode. So it does nothing when someone falls?\u201d",
         "Heel strikes look like falls, so the shoe asks a better question: was there a trip, and did walking stop? A stumble followed by 30 s of stillness alerts the family. The SOS button still works.",
         "Fall alert after the trip"),
        ("\u201cWho wears a brick on their shoe? Who pays for this?\u201d",
         "Today\u2019s pod is a hackathon board; the battery build is designed and the goal is a clip the size of a tracker tag. Buyers: senior-living operators and home-care agencies. Gait speed gives clinicians a number they already use.",
         "Gait card"),
    ]
    y = 432
    for q, a, proof in qs:
        card(c, M, y - 62, W - 2 * M, 66, r=8)
        para(c, M + 16, y - 18, q, "GillI", 12, INK, 250, 14)
        para(c, M + 284, y - 18, a, "Gill", 10.5, INK, W - 2 * M - 284 - 150, 13)
        pill(c, W - M - 140, y - 24, proof, TEAL, size=8)
        y -= 74
    text(c, M, 42, "Who answers: A takes 1 and 5, B takes 3, C takes 2 and 4. Check the 15 cm / 5 % figures against make test before quoting them.",
         "GillI", 9.5, MUTED)


def p_next(c):
    page(c, 12, "11  \u00b7  Next steps", "The obvious next moves, in order",
         "When asked what is next, name the first item in each column. It shows we know where the hard parts are.")
    cols = [
        ("Before demo day", AMBER, [
            "Walk the demo route 10 times on the real shoe; tune the 2.5 g stumble threshold so normal walking never triggers it.",
            "Time a 10 m walk with a stopwatch and check it against the gait card speed.",
            "Rehearse the trip-then-stillness beat with the simulated walk as a backup.",
            "Pre-record the perfect run as the backup video.",
        ]),
        ("Next month", PURPLE, [
            "Battery build (LiPo, charger, boost) in a printed clip enclosure.",
            "Push notifications (APNs) so alerts arrive with the app closed.",
            "Daily and weekly gait trend for the family: \u201cwalking 8 % slower than last week\u201d.",
            "Second shoe for left/right symmetry, a strong fall-risk signal.",
        ]),
        ("Next quarter", TEAL, [
            "Usability sessions with older adults: buzz strength, voice wording, fit.",
            "Collect labelled trips in the Research Studio; train a learned stumble model.",
            "Multi-room maps with re-anchoring at doorways.",
            "Pilot with one senior-living partner; measure warnings, stumbles and falls.",
        ]),
    ]
    cw = (W - 2 * M - 2 * 16) / 3
    for i, (head, col, pts) in enumerate(cols):
        x = M + i * (cw + 16)
        card(c, x, 60, cw, 370)
        c.setFillColor(col)
        c.roundRect(x, 422, cw, 8, 4, stroke=0, fill=1)
        label(c, x + 18, 398, head, col)
        bullets(c, x + 18, 374, pts, cw - 36, size=11, gap=8, dot=col)


def main():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("EchoStep: Final Demo Plan")
    c.setAuthor("Lifeline team")
    for fn in (p_cover, p_story, p_runshow, p_stage, p_features, p_brainstorm, p_script, p_risks, p_prep, p_wow, p_hard, p_next):
        fn(c)
        c.showPage()
    c.save()
    print(OUT)


if __name__ == "__main__":
    main()

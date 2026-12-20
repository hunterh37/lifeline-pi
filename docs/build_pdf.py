"""Build docs/Lifeline-Concept.pdf (run: python3 docs/build_pdf.py). Needs reportlab."""
import csv
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "Lifeline-Concept.pdf"
RED = colors.HexColor("#D7263D")
INK = colors.HexColor("#1B1B1E")
MUTED = colors.HexColor("#5C6370")
TINT = colors.HexColor("#FBEAEC")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=RED, fontSize=18, spaceBefore=14, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=INK, fontSize=13, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("B", parent=ss["BodyText"], fontSize=10.2, leading=14.5, textColor=INK)
SMALL = ParagraphStyle("S", parent=BODY, fontSize=8.4, leading=11)
BUL = ParagraphStyle("Bul", parent=BODY, leftIndent=14, bulletIndent=4)
COVER_T = ParagraphStyle("CT", parent=ss["Title"], fontSize=40, textColor=RED, alignment=TA_CENTER, leading=46)
COVER_S = ParagraphStyle("CS", parent=BODY, fontSize=14, alignment=TA_CENTER, textColor=MUTED, leading=20)

story = []
P = lambda t, s=BODY: story.append(Paragraph(t, s))
def bullets(items):
    for i in items:
        story.append(Paragraph(i, BUL, bulletText="\u2022"))
def table(rows, widths, header=True, font=9):
    data = [[Paragraph(str(c), ParagraphStyle("c", parent=SMALL, fontSize=font, leading=font + 3)) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D0D3D8")),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F7F9")]),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), RED), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(style))
    story.append(t)
def callout(text):
    t = Table([[Paragraph(text, BODY)]], colWidths=[6.5 * inch])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEBEFORE", (0, 0), (0, -1), 3, RED),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(t)

# ── Cover ──────────────────────────────────────────────────────────────
story += [Spacer(1, 1.8 * inch), Paragraph("Lifeline Pi", COVER_T), Spacer(1, 10),
          Paragraph("A Life Alert-style emergency pendant built on Raspberry Pi,<br/>with a real-time iOS caregiver app", COVER_S),
          Spacer(1, 0.5 * inch),
          Paragraph("Hackathon Concept &amp; Planning Document", ParagraphStyle("x", parent=COVER_S, textColor=INK, fontSize=12)),
          Spacer(1, 6),
          Paragraph("github.com/hunterh37/lifeline-pi &nbsp;\u00b7&nbsp; December 2026", COVER_S),
          Spacer(1, 1.6 * inch)]
callout("<b>One-liner:</b> Press a button or fall down, and within ten seconds the people who love you get a "
        "push notification with what happened, where, and a one-tap way to respond. No monthly contract, under $100 of parts.")
story.append(PageBreak())

# ── 1. Problem ─────────────────────────────────────────────────────────
P("1. The problem", H1)
P("Falls are the leading cause of injury for adults over 65; roughly one in four older adults falls each year, and many "
  "cannot get up on their own. Time on the floor (the \"long lie\") drives complications like dehydration, pressure "
  "injuries and hospital stays. Commercial personal emergency response systems (Life Alert, Medical Guardian, Apple Watch "
  "fall detection) exist, but they share three gaps:")
bullets(["<b>Cost and lock-in</b> \u2014 $30-$50/month contracts routed through a call center the family never sees.",
         "<b>Caregiver blind spot</b> \u2014 family members are often the actual first responders, yet get the information last.",
         "<b>Wrong form factor</b> \u2014 a $400 smartwatch that must be charged nightly is a poor fit for many seniors."])
P("2. Our solution", H1)
P("<b>Lifeline Pi</b> is a wearable pendant (Raspberry Pi Zero 2 W) with a big SOS button and an IMU that detects falls. "
  "Every alert gets a 15-second local countdown so the wearer can cancel false alarms, then goes to a lightweight relay "
  "server that instantly fans it out to an iOS app used by family and caregivers. The caregiver taps <i>I'm on it</i>, "
  "and the pendant chimes so the wearer knows help is coming.")
table([["", "Life Alert-style service", "Smartwatch", "Lifeline Pi"],
       ["Upfront cost", "$0-$200", "$250-$450", "~$90 parts"],
       ["Monthly fee", "$30-$50", "Cellular plan optional", "$0 (self-hosted relay)"],
       ["Who is notified", "Call center", "Emergency contacts via SMS", "Family app: live push + status"],
       ["Wearer feedback", "Voice from base station", "Watch screen", "Beeps, vibration, help-coming chime"],
       ["Open / hackable", "No", "No", "Yes: MIT licensed"]],
      [1.3 * inch, 1.75 * inch, 1.6 * inch, 1.85 * inch])

# ── 3. Brainstorm ──────────────────────────────────────────────────────
P("3. Brainstorm: ideas we considered", H1)
P("We generated ideas across three axes (trigger, feedback, network) and picked the smallest set that makes a "
  "convincing live demo. Everything not in the MVP is kept as a stretch goal.")
table([["Idea", "Value", "Effort", "Decision"],
       ["SOS button (hold 1 s)", "Must-have, works when conscious", "Low", "MVP"],
       ["IMU fall detection (free-fall, impact, stillness)", "Works when unconscious; the wow moment", "Medium", "MVP"],
       ["Cancel countdown with beeps/vibration", "Kills false alarms, builds trust", "Low", "MVP"],
       ["Caregiver iOS app with live feed + ack", "The differentiator vs call centers", "Medium", "MVP"],
       ["Help-is-coming chime when acked", "Closes the loop for the wearer", "Low", "MVP"],
       ["Heartbeat / device offline + battery", "Caregivers trust a silent device", "Low", "MVP"],
       ["Push via APNs (critical alerts)", "Alerts even when app closed", "Medium (needs dev account)", "Stretch"],
       ["GPS in alert + map", "Useful outside the home", "Medium", "Stretch"],
       ["Voice keyword \"help me\" (offline Vosk)", "Hands-free trigger", "High", "Stretch"],
       ["Inactivity alert (no motion for N hours)", "Catches silent emergencies", "Low", "Stretch"],
       ["Twilio SMS / auto-call escalation if unacked", "Redundancy", "Medium", "Stretch"],
       ["Wearer-side iPhone/BLE pairing, LTE-M modem", "Works away from Wi-Fi", "High", "Future"],
       ["ML fall classifier trained on SisFall dataset", "Better accuracy", "High", "Future"]],
      [2.45 * inch, 2.15 * inch, 1.05 * inch, 0.85 * inch])

# ── 4. Architecture ────────────────────────────────────────────────────
story.append(PageBreak())
P("4. System architecture", H1)
arch = Table([[Paragraph("<b>Pendant</b><br/>Pi Zero 2 W<br/>MPU-6050 IMU<br/>SOS button<br/>Buzzer, LED, vibe<br/>LiPo + boost", SMALL),
               Paragraph("HTTPS<br/>alert + heartbeat<br/>\u2192<br/>\u2190<br/>poll for ack", ParagraphStyle("a", parent=SMALL, alignment=TA_CENTER)),
               Paragraph("<b>Relay server</b><br/>FastAPI (Python)<br/>REST + WebSocket<br/>Push notifier<br/>ngrok / Fly.io", SMALL),
               Paragraph("APNs push<br/>WebSocket<br/>\u2192<br/>\u2190<br/>ack / resolve", ParagraphStyle("a", parent=SMALL, alignment=TA_CENTER)),
               Paragraph("<b>iOS app</b><br/>SwiftUI, iOS 17<br/>Alerts, detail, map<br/>Devices, settings<br/>I'm on it / Call 911", SMALL)]],
             colWidths=[1.45 * inch, 1.05 * inch, 1.45 * inch, 1.05 * inch, 1.5 * inch])
arch.setStyle(TableStyle([("BOX", (0, 0), (0, 0), 1.2, RED), ("BOX", (2, 0), (2, 0), 1.2, RED), ("BOX", (4, 0), (4, 0), 1.2, RED),
                          ("BACKGROUND", (0, 0), (0, 0), TINT), ("BACKGROUND", (2, 0), (2, 0), TINT), ("BACKGROUND", (4, 0), (4, 0), TINT),
                          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
story += [arch, Spacer(1, 10)]
P("Monorepo layout", H2)
table([["Path", "Contents"],
       ["device/", "Python 3.11 firmware: fall_detector.py (state machine, unit tested), hardware.py (gpiozero + I2C, plus a keyboard simulator), client.py (retry + offline queue), systemd unit"],
       ["server/", "FastAPI relay: /alerts, /alerts/{id}/ack|resolve, /devices/{id}/heartbeat, /push/register, /ws; in-memory store; pytest suite"],
       ["ios/", "SwiftUI caregiver app generated by XcodeGen (project.yml): AlertStore with WebSocket live feed, APIClient, views"],
       ["shared/", "alert.schema.json: the single contract all three components follow"],
       ["hardware/", "BOM.md, BOM.csv, WIRING.md (pinout and bring-up checklist)"],
       ["docs/", "This document and build_pdf.py that generates it"]],
      [1.0 * inch, 5.5 * inch])
P("Fall detection algorithm", H2)
P("The IMU is sampled at 50 Hz and the acceleration magnitude |a| = sqrt(x<super>2</super> + y<super>2</super> + z<super>2</super>) "
  "is fed through a three-phase state machine:")
bullets(["<b>Free-fall:</b> |a| drops below 0.4 g (body falling).",
         "<b>Impact:</b> |a| exceeds 2.5 g within 1.0 s of free-fall.",
         "<b>Stillness:</b> |a| stays within 1 g \u00b1 0.25 g for 2 s (person not getting up). Movement soon after impact resets it."])
P("All thresholds live in config.toml so we can tune on-site with pillow-drop tests. Four unit tests cover the true fall, a jump with "
  "no stillness, an impact with no free-fall, and an impact outside the window.")

# ── 5. User flows ──────────────────────────────────────────────────────
story.append(CondPageBreak(3 * inch))
P("5. Alert lifecycle", H1)
table([["#", "Step", "Wearer experiences", "Caregiver experiences"],
       ["1", "Trigger", "Holds SOS 1 s, or falls", "-"],
       ["2", "Countdown (15 s)", "Beeps, flashing LED, vibration; tap to cancel", "-"],
       ["3", "Send", "Device POSTs alert (retries, queues if offline)", "-"],
       ["4", "Notify", "-", "Push + haptic: \"Fall detected, impact 3.4 g\""],
       ["5", "Acknowledge", "Help-is-coming chime", "Taps I'm on it; others see who responded"],
       ["6", "Resolve", "-", "Marks resolved with a note; kept in history"]],
      [0.3 * inch, 1.2 * inch, 2.5 * inch, 2.5 * inch])

# ── 6. Hardware ────────────────────────────────────────────────────────
story.append(PageBreak())
P("6. Hardware list", H1)
rows = list(csv.DictReader(open(ROOT / "hardware" / "BOM.csv")))
data = [["Category", "Item", "Qty", "~USD", "Purpose"]]
for r in rows:
    data.append([r["category"], r["item"], r["qty"], f"${float(r['approx_unit_usd']):g}", r["purpose"]])
table(data, [0.95 * inch, 2.35 * inch, 0.4 * inch, 0.55 * inch, 2.25 * inch], font=8)
story.append(Spacer(1, 6))
P("Minimum pendant build is about <b>$90</b>; everything including optional parts and tools is about <b>$210</b>. "
  "Prices are approximate retail. A USB power bank can replace the LiPo + PowerBoost for the demo.", SMALL)
P("Pinout (BCM)", H2)
table([["Signal", "Pi pin", "Connects to"],
       ["3V3 / GND", "1 / 6", "MPU-6050 VCC / GND (common ground)"],
       ["I2C SDA / SCL", "GPIO2 / GPIO3", "MPU-6050 (0x68), MAX17048 fuel gauge (0x36)"],
       ["SOS button", "GPIO17", "Button to GND, internal pull-up"],
       ["LED", "GPIO27", "330 ohm resistor, LED, GND"],
       ["Buzzer", "GPIO22", "Active piezo buzzer"],
       ["Vibration", "GPIO23", "1 k ohm to 2N2222 base; motor on collector with flyback diode"],
       ["GPS (opt.)", "GPIO14 / 15", "NEO-6M UART"]],
      [1.4 * inch, 1.3 * inch, 3.8 * inch])

# ── 7. Plan ────────────────────────────────────────────────────────────
P("7. Build plan (36-hour hackathon)", H1)
table([["Time", "Hardware lead", "Backend lead", "iOS lead", "Milestone"],
       ["0-3 h", "Flash SD, enable I2C, i2cdetect shows IMU", "Relay up locally, ngrok URL shared", "App builds, points at relay", "Hello world end to end"],
       ["3-10 h", "Button, LED, buzzer wired; SOS works", "Alert lifecycle + WebSocket", "Alerts list + detail + ack", "SOS reaches phone"],
       ["10-18 h", "IMU fall detection, pillow-drop tuning", "Heartbeat, offline status, push hook", "Devices tab, haptics, polish", "Fall reaches phone"],
       ["18-24 h", "Sleep / battery build", "Sleep", "Sleep", "-"],
       ["24-30 h", "Solder onto protoboard, enclosure", "APNs or SMS escalation (stretch)", "Map + resolve notes (stretch)", "Wearable prototype"],
       ["30-34 h", "Reliability tests (20 drops)", "Seed demo data, deploy", "App icon, screenshots", "Feature freeze"],
       ["34-36 h", "Rehearse demo x3", "Rehearse demo x3", "Rehearse demo x3", "Pitch"]],
      [0.6 * inch, 1.55 * inch, 1.45 * inch, 1.4 * inch, 1.5 * inch], font=8)

P("8. Demo script (3 minutes)", H1)
bullets(["<b>0:00 Hook.</b> \"My grandmother fell and lay on the floor for six hours.\" (use a real team story if you have one)",
         "<b>0:30 SOS.</b> Hold the pendant button; the room hears beeps; the projected iPhone lights up with the alert.",
         "<b>1:00 Ack.</b> Tap <i>I'm on it</i>; the pendant plays the help-is-coming chime.",
         "<b>1:30 Fall.</b> Drop the pendant onto a cushion; countdown; the fall alert arrives with impact g-force.",
         "<b>2:00 False alarm.</b> Trigger again and tap to cancel; nothing is sent. Explain why this builds trust.",
         "<b>2:30 Close.</b> $90 of parts, no subscription, open source; show architecture slide and what's next."])

P("9. Risks and mitigations", H1)
table([["Risk", "Mitigation"],
       ["Venue Wi-Fi blocks devices / captive portal", "Bring a phone hotspot; Pi preconfigured with its SSID"],
       ["APNs needs paid account + time", "WebSocket live feed + local notification works without it; APNs is stretch"],
       ["False positives from sitting down hard", "Three-phase detector + 15 s cancel; thresholds in config"],
       ["Hardware dies on demo day", "Simulator mode (python -m lifeline --simulate) runs the same flow from a laptop"],
       ["Battery life", "Zero 2 W ~5-6 h on 1200 mAh is enough for a demo; production would use a microcontroller (nRF52/ESP32)"]],
      [2.4 * inch, 4.1 * inch])

P("10. Judging angles and what's next", H1)
bullets(["<b>Impact:</b> aging population, family caregivers, measurable time-to-help.",
         "<b>Technical depth:</b> real sensor fusion on device, real-time pipeline, native app.",
         "<b>Completeness:</b> working hardware + backend + iOS, with tests and docs.",
         "<b>Next:</b> ESP32/nRF52 pendant for week-long battery, LTE-M, ML classifier on SisFall, Apple Watch companion, "
         "escalation ladder (family, then neighbor, then 911), HIPAA-aware hosting."])
story.append(Spacer(1, 10))
P("<i>Disclaimer: Lifeline Pi is a hackathon prototype, not a certified medical device or monitoring service.</i>", SMALL)


def footer(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(inch, 0.55 * inch, "Lifeline Pi \u00b7 Hackathon concept")
    canvas.drawRightString(letter[0] - inch, 0.55 * inch, f"Page {doc.page}")
    canvas.setStrokeColor(RED)
    canvas.line(inch, letter[1] - 0.6 * inch, letter[0] - inch, letter[1] - 0.6 * inch)
    canvas.restoreState()


SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=0.85 * inch,
                  bottomMargin=0.85 * inch, title="Lifeline Pi: Hackathon Concept", author="Lifeline Pi team").build(
    story, onFirstPage=footer, onLaterPages=footer)
print(f"wrote {OUT}")

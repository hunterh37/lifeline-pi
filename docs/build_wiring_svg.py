"""Generates hardware/ESP32-WIRING.svg (ESP32 + BMI160 + HC-SR04 + pendant outputs).

Pins follow esp32/include/pins.h; edit both together.   python3 docs/build_wiring_svg.py
"""
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "hardware" / "ESP32-WIRING.svg"
W, H = 1100, 780
C = {"3V3": "#c62828", "5V": "#ef6c00", "GND": "#191919", "SDA": "#257de0", "SCL": "#6a4ce2", "sig": "#008a6e"}
o: list[str] = []
a = o.append


def text(x, y, s, **k):
    attrs = " ".join(f'{kk.replace("_", "-")}="{v}"' for kk, v in k.items())
    a(f'<text x="{x}" y="{y}" {attrs}>{s}</text>')


def box(x, y, w, h, title, sub=None, fill="#f6f7f9"):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#444" stroke-width="1.5"/>')
    text(x + w / 2, y + 22, title, text_anchor="middle", font_weight="bold", font_size="15")
    if sub:
        text(x + w / 2, y + 40, sub, text_anchor="middle", fill="#555", font_size="12")


def wire(x1, y1, x2, y2, col, label=None):
    a(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2.5"/>')
    if label:
        text((x1 + x2) / 2, y1 - 6, label, text_anchor="middle", font_size="11", fill=col)


def dot(x, y):
    a(f'<circle cx="{x}" cy="{y}" r="4" fill="#444"/>')


def tag(x, y, net, anchor="start"):
    w = 8 * len(net) + 14
    xx = x if anchor == "start" else x - w
    a(f'<rect x="{xx}" y="{y - 10}" width="{w}" height="20" rx="10" fill="{C[net]}"/>')
    text(xx + w / 2, y + 4, net, text_anchor="middle", fill="#fff", font_size="11", font_weight="bold")


def resistor(x, y, label, vertical=False):
    if vertical:
        a(f'<rect x="{x - 15}" y="{y}" width="30" height="18" rx="3" fill="#fff" stroke="#444"/>')
        text(x, y + 13, label, text_anchor="middle", font_size="11")
    else:
        a(f'<rect x="{x}" y="{y - 9}" width="30" height="18" rx="3" fill="#fff" stroke="#444"/>')
        text(x + 15, y + 4, label, text_anchor="middle", font_size="11")


a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
  'font-family="Helvetica, Arial, sans-serif" font-size="13">')
a('<rect width="100%" height="100%" fill="#ffffff"/>')
text(30, 36, "ESP32 research pod: BMI160 IMU + HC-SR04 sonar (EchoStep) + pendant outputs",
     font_size="20", font_weight="bold", fill="#191919")
text(30, 58, "Pin map = esp32/include/pins.h. Lines are wires; a coloured tag is a net "
     "(every tag with the same name is the same wire).", fill="#555")

# ESP32
ex, ey, ew, eh = 430, 110, 240, 480
box(ex, ey, ew, eh, "ESP32-WROOM-32", "DevKit")
for n, y in [("3V3", 170), ("GND", 210), ("GPIO21", 290), ("GPIO22", 330), ("GPIO34", 420)]:
    dot(ex, y); text(ex + 10, y + 4, n)
for n, y in [("VIN (5V)", 170), ("GND", 210), ("GPIO18", 290), ("GPIO19", 330), ("GPIO16", 450), ("GPIO17", 490)]:
    dot(ex + ew, y); text(ex + ew - 10, y + 4, n, text_anchor="end")
for n, x in [("GPIO27", 470), ("GPIO25", 530), ("GPIO26", 590), ("GPIO2", 640)]:
    dot(x, ey + eh); text(x, ey + eh - 10, n, text_anchor="middle", font_size="12")
text(ex + ew / 2, ey + eh - 34, "GPIO2 = on-board LED", text_anchor="middle", fill="#555", font_size="12")
wire(ex + ew, 170, ex + ew + 36, 170, C["5V"]); tag(ex + ew + 38, 170, "5V")
wire(ex + ew, 210, ex + ew + 36, 210, C["GND"]); tag(ex + ew + 38, 210, "GND")

# BMI160
bx, by = 70, 100
box(bx, by, 190, 320, "BMI160 breakout", "I2C 0x68 (SDO to GND)")
pins = [("VIN", 170, "3V3"), ("GND", 210, "GND"), ("SDA", 290, "SDA"), ("SCL", 330, "SCL"),
        ("CS", 370, "3V3"), ("SDO", 400, "GND")]
for n, y, net in pins:
    dot(bx + 190, y); text(bx + 180, y + 4, n, text_anchor="end")
for n, y, net in pins[:4]:
    wire(bx + 190, y, ex, y, C[net], net)
for n, y, net in pins[4:]:
    wire(bx + 190, y, bx + 232, y, C[net]); tag(bx + 234, y, net)
for i, s in enumerate(["CS tied high keeps the BMI160 in I2C mode.",
                       "SDO to 3V3 instead = address 0x69 (firmware tries both).",
                       "3.3 V supply only. Most breakouts have I2C pull-ups."]):
    text(30, 470 + i * 17, s, font_size="12", fill="#555")

# Battery sense (optional)
wire(ex, 420, 330, 420, C["sig"], "BATT sense")
a('<rect x="270" y="410" width="60" height="20" rx="4" fill="#fff" stroke="#444"/>')
text(300, 424, "100k/100k", text_anchor="middle", font_size="11")
text(262, 445, "LiPo+ (optional)", text_anchor="end", font_size="12", fill="#555")


def sonar(x, y, h, title, trig, echo, yt, ye):
    box(x, y, 190, h, title, None, "#f3f8f6")
    yv, yg = ye + 30, ye + 55
    for n, yy in [("TRIG", yt), ("ECHO", ye), ("VCC", yv), ("GND", yg)]:
        dot(x, yy); text(x + 10, yy + 4, n)
    wire(ex + ew, yt, x, yt, C["sig"], f"TRIG {trig}")
    r1 = x - 70                                   # 1k in series, 5 V side on the right
    wire(r1 + 30, ye, x, ye, C["5V"])
    resistor(r1, ye, "1k")
    j = ex + ew + 40                              # junction near the ESP32 pin, 2k to GND below it
    wire(ex + ew, ye, r1, ye, C["sig"])
    text((j + r1) / 2 - 15, ye - 6, f"ECHO {echo} (3.3 V side)", text_anchor="middle", font_size="11", fill=C["sig"])
    dot(j, ye)
    a(f'<line x1="{j}" y1="{ye}" x2="{j}" y2="{ye + 14}" stroke="#444" stroke-width="2"/>')
    resistor(j, ye + 14, "2k", vertical=True)
    a(f'<line x1="{j}" y1="{ye + 32}" x2="{j}" y2="{ye + 40}" stroke="#444" stroke-width="2"/>')
    tag(j - 20, ye + 50, "GND")
    wire(x - 36, yv, x, yv, C["5V"]); tag(x - 38, yv, "5V", "end")
    wire(x - 36, yg, x, yg, C["GND"]); tag(x - 38, yg, "GND", "end")


sonar(880, 240, 170, "HC-SR04 #1 (toe)", "GPIO18", "GPIO19", 290, 330)
sonar(880, 418, 172, "HC-SR04 #2 (side)", "GPIO16", "GPIO17", 450, 490)
text(975, 608, "#2 is optional", text_anchor="middle", font_size="12", fill="#555")

# Pendant outputs
oy = ey + eh
for i, (x, t1, t2) in enumerate([(470, "SOS button to GND", "internal pull-up"),
                                 (530, "Active buzzer +", "buzzer - to GND"),
                                 (590, "1k to NPN base", "motor on collector, diode across motor"),
                                 (640, "LED", "on-board")]):
    yy = oy + 30 + i * 26
    a(f'<line x1="{x}" y1="{oy}" x2="{x}" y2="{yy}" stroke="{C["sig"]}" stroke-width="2.5"/>')
    a(f'<line x1="{x}" y1="{yy}" x2="700" y2="{yy}" stroke="{C["sig"]}" stroke-width="2.5"/>')
    text(708, yy + 4, f'{t1}<tspan fill="#555" font-size="12"> · {t2}</tspan>')

text(30, 735, "HC-SR04 needs 5 V: on USB power use VIN. A bare LiPo has no 5 V rail: add a boost converter, "
     "or use the 3.3 V-capable HC-SR04P.", font_size="12", fill="#555")
text(30, 753, "The 1k/2k ECHO divider is mandatory on 5 V parts: ESP32 pins are not 5 V tolerant.",
     font_size="12", fill="#555")
a("</svg>")
OUT.write_text("\n".join(o))
print(f"wrote {OUT}")

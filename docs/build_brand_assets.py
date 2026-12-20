"""Build the Steady (direction 04) logo assets from the same curve as docs/build_brand_pdf.py.

Writes:
  ios/Lifeline/Assets.xcassets/AppIcon.appiconset   1024 px app icon (full-bleed; iOS masks the corners)
  ios/Lifeline/Assets.xcassets/AccentColor.colorset Night Indigo
  studio/public/favicon.svg                          rounded-square mark for the Research Studio

Run: python3 docs/build_brand_assets.py   (needs Pillow)
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
INDIGO, WHITE, TEAL = "#2B2D5C", "#FFFFFF", "#2E8C80"


def wave(cx, cy, r, flip_y=True):
    """The settle wave: a damped oscillation from -0.64r to 0.4r (same maths as mark() in the PDF)."""
    pts = []
    for i in range(61):
        t = i / 60
        y = 0.46 * math.exp(-3.0 * t) * math.sin(2 * math.pi * 2.0 * t)
        pts.append((cx + (-0.64 + 1.04 * t) * r, cy - y * r if flip_y else cy + y * r))
    return pts


def app_icon(size=1024, ss=4):
    S = size * ss
    img = Image.new("RGB", (S, S), INDIGO)
    d = ImageDraw.Draw(img)
    c, r = S / 2, S * 0.40      # the mark's glyph at icon scale
    w = int(r * 0.12)
    pts = wave(c - 0.06 * r, c, r)
    d.line(pts, fill=WHITE, width=w, joint="curve")
    for x, y in (pts[0], pts[-1]):  # round caps
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=WHITE)
    dx, dr = c + 0.52 * r, r * 0.12
    d.ellipse([dx - dr, c - dr, dx + dr, c + dr], fill=TEAL)
    return img.resize((size, size), Image.LANCZOS)


def favicon_svg():
    r, c = 32, 32
    pts = wave(c, c, r)
    path = "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in pts)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect width="64" height="64" rx="16" fill="{INDIGO}"/>'
        f'<path d="{path}" fill="none" stroke="{WHITE}" stroke-width="3.84" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{c + 0.58 * r:.2f}" cy="{c}" r="{0.12 * r:.2f}" fill="{TEAL}"/>'
        "</svg>\n"
    )


def main():
    cat = ROOT / "ios/Lifeline/Assets.xcassets"
    info = {"info": {"author": "xcode", "version": 1}}
    (cat).mkdir(parents=True, exist_ok=True)
    (cat / "Contents.json").write_text(json.dumps(info, indent=2) + "\n")

    icon_dir = cat / "AppIcon.appiconset"
    icon_dir.mkdir(exist_ok=True)
    app_icon().save(icon_dir / "AppIcon.png")
    (icon_dir / "Contents.json").write_text(json.dumps({
        "images": [{"filename": "AppIcon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}],
        **info}, indent=2) + "\n")

    accent = cat / "AccentColor.colorset"
    accent.mkdir(exist_ok=True)
    (accent / "Contents.json").write_text(json.dumps({
        "colors": [{"idiom": "universal", "color": {"color-space": "srgb", "components": {
            "red": "0x2B", "green": "0x2D", "blue": "0x5C", "alpha": "1.000"}}}],
        **info}, indent=2) + "\n")

    pub = ROOT / "studio/public"
    pub.mkdir(exist_ok=True)
    (pub / "favicon.svg").write_text(favicon_svg())
    print("wrote", icon_dir, accent, pub / "favicon.svg")


if __name__ == "__main__":
    main()

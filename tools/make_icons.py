#!/usr/bin/env python3
"""
Build every icon the site and the installed app need, from assets/img/favicon.svg.

Run after changing the mark:
    python3 tools/make_icons.py

Uses ImageMagick to rasterise the SVG (the mark is authored in SVG so it stays
crisp at any size), then Pillow to assemble the platform-specific variants.
"""

import os
import subprocess
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "assets", "img")
SVG = os.path.join(IMG, "favicon.svg")

CREAM = (247, 240, 225, 255)   # --paper, so maskable icons blend into the page
SIZES = [32, 180, 192, 512]


def rasterise(size):
    """Render the SVG mark at a square pixel size."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        out = tmp.name
    try:
        subprocess.run(
            ["convert", "-background", "none", "-density", "384",
             SVG, "-resize", f"{size}x{size}", out],
            check=True, capture_output=True)
        return Image.open(out).convert("RGBA")
    finally:
        os.unlink(out)


def main():
    os.makedirs(IMG, exist_ok=True)
    base = {s: rasterise(s) for s in SIZES}

    # Browser tab / bookmarks
    base[32].save(os.path.join(IMG, "favicon-32.png"), optimize=True)

    # Android, Chrome, Edge, and the PWA manifest
    base[192].save(os.path.join(IMG, "icon-192.png"), optimize=True)
    base[512].save(os.path.join(IMG, "icon-512.png"), optimize=True)

    # iOS home screen: no transparency, iOS applies its own rounding
    apple = Image.new("RGB", (180, 180), CREAM[:3])
    apple.paste(base[180], (0, 0), base[180])
    apple.save(os.path.join(IMG, "apple-touch-icon.png"), optimize=True)

    # Maskable: Android crops to a circle or squircle, so the artwork has to
    # sit inside the centre 80% safe zone on a full-bleed background.
    maskable = Image.new("RGBA", (512, 512), CREAM)
    inner = rasterise(410)                      # 80% of 512
    maskable.paste(inner, ((512 - 410) // 2, (512 - 410) // 2), inner)
    maskable.convert("RGB").save(
        os.path.join(IMG, "icon-maskable-512.png"), optimize=True)

    for name in ["favicon-32.png", "icon-192.png", "icon-512.png",
                 "apple-touch-icon.png", "icon-maskable-512.png"]:
        p = os.path.join(IMG, name)
        print("  %-26s %5dx%-5d %6.1f KB" % (
            name, Image.open(p).size[0], Image.open(p).size[1],
            os.path.getsize(p) / 1024))
    print("icons written to assets/img/")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Build every icon the site and the installed app need.

Two sources are used, on purpose:

  * assets/img/app-icon-candidate.jpg  - the cartoon of Grandma Betty. This is
    what goes on a phone home screen, because that is the picture the family
    will recognise at a glance.
  * assets/img/favicon.svg             - the small vector mark, used for the
    browser tab where a detailed illustration would turn to mush.

Run after changing either:
    python3 tools/make_icons.py
"""

import os
import subprocess
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "assets", "img")
SVG = os.path.join(IMG, "favicon.svg")
CARTOON = os.path.join(IMG, "app-icon-candidate.jpg")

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


def edge_colour(im):
    """The average colour of the outer 4% of the image.

    Used as the surround for maskable icons so the artwork sits on a colour
    that already belongs to the picture instead of a hard-edged block.
    """
    w, h = im.size
    band = max(1, int(min(w, h) * 0.04))
    strips = [im.crop((0, 0, w, band)), im.crop((0, h - band, w, h)),
              im.crop((0, 0, band, h)), im.crop((w - band, 0, w, h))]
    px = []
    for s in strips:
        px.extend(list(s.resize((32, 32)).getdata()))
    n = len(px)
    return tuple(sum(p[i] for p in px) // n for i in range(3))


def square(im):
    """Centre-crop to a square without distorting the artwork."""
    w, h = im.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    return im.crop((left, top, left + side, top + side))


def main():
    os.makedirs(IMG, exist_ok=True)
    base = {s: rasterise(s) for s in SIZES}

    use_cartoon = os.path.isfile(CARTOON)
    if use_cartoon:
        art = Image.open(CARTOON).convert("RGB")
        art = square(art)
        surround = edge_colour(art)
        print("  app icon source: %s (%dx%d), surround %s"
              % (os.path.basename(CARTOON), art.size[0], art.size[1], surround))

        # Browser tab and bookmarks: the cartoon reads fine at 32px because
        # it is a face, which is the most recognisable shape there is.
        art.resize((32, 32), Image.LANCZOS).save(
            os.path.join(IMG, "favicon-32.png"), optimize=True)

        # Android, Chrome, Edge and the PWA manifest
        art.resize((192, 192), Image.LANCZOS).save(
            os.path.join(IMG, "icon-192.png"), optimize=True)
        art.resize((512, 512), Image.LANCZOS).save(
            os.path.join(IMG, "icon-512.png"), optimize=True)

        # iOS home screen: no transparency, iOS applies its own rounding
        art.resize((180, 180), Image.LANCZOS).save(
            os.path.join(IMG, "apple-touch-icon.png"), optimize=True)

        # Maskable: Android crops to a circle or squircle, so the artwork has
        # to sit inside the centre 80% safe zone on a full-bleed background.
        # The cartoon is scaled down rather than cropped, so nothing of her
        # is lost to the mask.
        maskable = Image.new("RGB", (512, 512), surround)
        inner = art.resize((410, 410), Image.LANCZOS)   # 80% of 512
        maskable.paste(inner, ((512 - 410) // 2, (512 - 410) // 2))
        maskable.save(os.path.join(IMG, "icon-maskable-512.png"), optimize=True)
    else:
        # Fall back to the vector mark if the cartoon is ever removed.
        base[32].save(os.path.join(IMG, "favicon-32.png"), optimize=True)
        base[192].save(os.path.join(IMG, "icon-192.png"), optimize=True)
        base[512].save(os.path.join(IMG, "icon-512.png"), optimize=True)
        apple = Image.new("RGB", (180, 180), CREAM[:3])
        apple.paste(base[180], (0, 0), base[180])
        apple.save(os.path.join(IMG, "apple-touch-icon.png"), optimize=True)
        maskable = Image.new("RGBA", (512, 512), CREAM)
        inner = rasterise(410)
        maskable.paste(inner, ((512 - 410) // 2, (512 - 410) // 2), inner)
        maskable.convert("RGB").save(
            os.path.join(IMG, "icon-maskable-512.png"), optimize=True)
        print("  no cartoon found - used the vector mark instead")

    for name in ["favicon-32.png", "icon-192.png", "icon-512.png",
                 "apple-touch-icon.png", "icon-maskable-512.png"]:
        p = os.path.join(IMG, name)
        print("  %-26s %5dx%-5d %6.1f KB" % (
            name, Image.open(p).size[0], Image.open(p).size[1],
            os.path.getsize(p) / 1024))
    print("icons written to assets/img/")


if __name__ == "__main__":
    main()

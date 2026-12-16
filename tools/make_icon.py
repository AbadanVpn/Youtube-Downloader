#!/usr/bin/env python3
"""Generate the app icon (dev-only tool; requires Pillow, not a runtime dep).

Design matches the in-app animated logo: a violet -> blue -> teal gradient
squircle with a white play triangle and equalizer bars. Drawn at 4x and
downscaled per size so every .ico entry stays crisp, including 16px.

Outputs (relative to the repo root):
    app_icon.ico          multi-size Windows icon (16..256)
    assets/app_icon.png   512x512 PNG (runtime window/tray icon)

Usage:  python tools/make_icon.py [--preview PATH]
"""

import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
MASTER = 2048  # supersampled canvas; everything is drawn in fractions of it

# Same palette as HeroLogo in main.py (idle state).
GRADIENT_STOPS = [(0.0, (124, 108, 255)), (0.55, (91, 140, 255)),
                  (1.0, (34, 211, 238))]


def _gradient(size):
    """Diagonal violet->blue->teal gradient (rendered small, scaled up)."""
    small = min(size, 256)
    img = Image.new("RGB", (small, small))
    px = img.load()
    stops = GRADIENT_STOPS
    for y in range(small):
        for x in range(small):
            t = (x + y) / (2 * (small - 1))
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                    px[x, y] = tuple(int(c0[i] + (c1[i] - c0[i]) * f)
                                     for i in range(3))
                    break
    return img.resize((size, size), Image.BICUBIC) if small != size else img


def draw_master(size=MASTER):
    """Return the icon as an RGBA image with transparent corners."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    inset = int(s * 0.045)            # breathing room for glow/shadow
    box = [inset, inset, s - inset, s - inset]
    radius = int(s * 0.235)           # squircle-ish corners

    # Soft drop shadow / glow under the tile.
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [box[0], box[1] + int(s * 0.018), box[2], box[3] + int(s * 0.018)],
        radius=radius, fill=(70, 60, 200, 150))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(s * 0.022)))

    # Gradient tile, masked to the rounded square.
    tile = _gradient(s).convert("RGBA")
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius, fill=255)
    img.paste(tile, (0, 0), mask)

    draw = ImageDraw.Draw(img, "RGBA")

    # Top sheen, fading out downwards (no hard edge).
    sheen_h = int(s * 0.52)
    fade = Image.new("L", (1, sheen_h))
    for yy in range(sheen_h):
        fade.putpixel((0, yy), int(54 * (1 - yy / sheen_h) ** 1.6))
    fade = fade.resize((s, sheen_h))
    alpha_full = Image.new("L", (s, s), 0)
    alpha_full.paste(fade, (0, box[1]))
    alpha_full = Image.composite(alpha_full, Image.new("L", (s, s), 0), mask)
    sheen = Image.new("RGBA", (s, s), (255, 255, 255, 255))
    sheen.putalpha(alpha_full)
    img.alpha_composite(sheen)
    draw = ImageDraw.Draw(img, "RGBA")

    # Hairline light border.
    draw.rounded_rectangle(box, radius=radius,
                           outline=(255, 255, 255, 90),
                           width=max(2, int(s * 0.006)))

    # White play triangle, optically centred, upper half.
    cx, cy = s * 0.515, s * 0.415
    tw, th = s * 0.30, s * 0.34
    tri = [(cx - tw / 2, cy - th / 2), (cx - tw / 2, cy + th / 2),
           (cx + tw / 2, cy)]
    # Rounded corners: draw on its own layer, blur, re-threshold alpha.
    tri_layer = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    ImageDraw.Draw(tri_layer).polygon(tri, fill=(255, 255, 255, 255))
    soft = tri_layer.getchannel("A").filter(
        ImageFilter.GaussianBlur(s * 0.0045))
    tri_layer.putalpha(soft.point(lambda a: 255 if a > 115 else 0))
    img.alpha_composite(tri_layer)
    draw = ImageDraw.Draw(img, "RGBA")

    # Equalizer bars under the play mark.
    bars = [0.52, 0.78, 1.0, 0.62]          # relative heights
    bar_w = s * 0.052
    gap = s * 0.038
    total_w = len(bars) * bar_w + (len(bars) - 1) * gap
    x = (s - total_w) / 2
    baseline = s * 0.775
    max_h = s * 0.155
    for rel in bars:
        h = max_h * rel
        draw.rounded_rectangle([x, baseline - h, x + bar_w, baseline],
                               radius=bar_w / 2,
                               fill=(255, 255, 255, 235))
        x += bar_w + gap
    return img


def render(size, master=None):
    master = master or draw_master()
    return master.resize((size, size), Image.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", help="also write a preview sheet PNG")
    args = parser.parse_args()

    master = draw_master()
    png_path = os.path.join(ROOT, "assets", "app_icon.png")
    os.makedirs(os.path.dirname(png_path), exist_ok=True)
    render(512, master).save(png_path)
    print("wrote", png_path)

    ico_path = os.path.join(ROOT, "app_icon.ico")
    render(256, master).save(
        ico_path, format="ICO",
        sizes=[(n, n) for n in ICO_SIZES],
        append_images=[render(n, master) for n in ICO_SIZES[:-1]])
    print("wrote", ico_path, ICO_SIZES)

    if args.preview:
        write_preview(args.preview, master)
        print("wrote", args.preview)


def write_preview(path, master):
    """Icon at real taskbar sizes on dark/light, plus a magnified 16px."""
    from PIL import ImageFont
    W, H = 980, 760
    sheet = Image.new("RGB", (W, H), (10, 12, 17))
    draw = ImageDraw.Draw(sheet)
    draw.rectangle([0, H // 2, W, H], fill=(238, 241, 247))
    font_path = os.path.join(ROOT, "assets", "fonts", "Vazirmatn-Bold.ttf")
    try:
        title_f = ImageFont.truetype(font_path, 30)
        label_f = ImageFont.truetype(font_path, 20)
    except OSError:
        title_f = label_f = ImageFont.load_default()
    draw.text((36, 26), "App icon — dark taskbar", font=title_f,
              fill=(244, 246, 251))
    draw.text((36, H // 2 + 22), "App icon — light taskbar", font=title_f,
              fill=(19, 23, 34))
    sizes = [256, 64, 32, 16]
    for row, top in enumerate((86, H // 2 + 82)):
        x = 40
        for n in sizes:
            icon = render(n, master)
            y = top + (256 - n)  # baseline aligned
            sheet.paste(icon, (x, y), icon)
            label = f"{n}px"
            draw.text((x + n // 2, top + 268), label, font=label_f,
                      anchor="ma",
                      fill=(244, 246, 251) if row == 0 else (19, 23, 34))
            x += n + 56
        # Magnified 16px (nearest-neighbour) to judge pixel readability.
        mag = render(16, master).resize((128, 128), Image.NEAREST)
        sheet.paste(mag, (x + 8, top + 128), mag)
        draw.text((x + 72, top + 268), "16px x8", font=label_f, anchor="ma",
                  fill=(244, 246, 251) if row == 0 else (19, 23, 34))
    sheet.save(path)


if __name__ == "__main__":
    sys.exit(main())

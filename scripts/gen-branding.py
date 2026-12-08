#!/usr/bin/env python3
"""
Generates the PM4K-TV launcher icons, TV banner and splash screens into
branding/overlay/, laid out like the Kodi source tree so prepare.py can copy
the folder over it. Run it again after changing colours or text, then commit
the PNGs (CI does not need Pillow).

    python3 scripts/gen-branding.py [path/to/font.ttf]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'branding', 'overlay')

BG = (16, 20, 24)
ACCENT = (255, 176, 0)
FG = (240, 240, 240)

FONT_CANDIDATES = [
    sys.argv[1] if len(sys.argv) > 1 else '',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
]
FONT = next(p for p in FONT_CANDIDATES if p and os.path.exists(p))


def font(size):
    return ImageFont.truetype(FONT, size)


def play_triangle(draw, cx, cy, h, color):
    w = h * 0.866
    draw.polygon([(cx - w / 3, cy - h / 2), (cx - w / 3, cy + h / 2), (cx + 2 * w / 3, cy)], fill=color)


def save(img, rel):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if rel.endswith('.jpg'):
        img.convert('RGB').save(path, quality=90, optimize=True)
    else:
        img.save(path, optimize=True)
    print('wrote', rel)


def icon(size, rgba=True, rounded=True):
    scale = 4
    s = size * scale
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.18), fill=BG)
    else:
        d.rectangle([0, 0, s, s], fill=BG)
    play_triangle(d, s * 0.5, s * 0.40, s * 0.40, ACCENT)
    f = font(int(s * 0.20))
    d.text((s * 0.5, s * 0.80), 'PM4K', font=f, fill=FG, anchor='mm')
    img = img.resize((size, size), Image.LANCZOS)
    return img if rgba else img.convert('RGB')


def wide(w, h, title_size, sub_size):
    img = Image.new('RGB', (w, h), BG)
    d = ImageDraw.Draw(img)
    play_triangle(d, w * 0.5, h * 0.36, h * 0.28, ACCENT)
    d.text((w * 0.5, h * 0.66), 'PM4K TV', font=font(title_size), fill=FG, anchor='mm')
    if sub_size:
        d.text((w * 0.5, h * 0.80), 'Plex on Kodi', font=font(sub_size), fill=(150, 150, 150), anchor='mm')
    return img


def notif(size):
    # Android notification icons must be white on transparent.
    scale = 4
    s = size * scale
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    play_triangle(ImageDraw.Draw(img), s * 0.5, s * 0.5, s * 0.8, (255, 255, 255, 255))
    return img.resize((size, size), Image.LANCZOS)


def main():
    densities = {'ldpi': 36, 'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
    for name, size in densities.items():
        save(icon(size), 'tools/android/packaging/media/drawable-{}/ic_launcher.png'.format(name))
    save(icon(512), 'tools/android/packaging/media/playstore.png')
    save(wide(320, 180, 34, 0), 'tools/android/packaging/media/drawable-xhdpi/banner.png')
    save(notif(36), 'tools/android/packaging/xbmc/res/drawable/notif_icon.png')

    save(wide(1920, 1080, 120, 0), 'media/applaunch_screen.png')
    save(wide(1920, 1080, 120, 0), 'media/splash.jpg')
    save(wide(320, 180, 34, 0), 'media/banner.png')
    for size in (16, 32, 48, 80, 120, 256):
        save(icon(size, rgba=False, rounded=False), 'media/icon{0}x{0}.png'.format(size))


if __name__ == '__main__':
    main()

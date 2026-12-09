"""
PM4K TV theme: deep purple and orange everywhere, applied by prepare.py to the
bundled PM4K (skin templates, colour constants, images) and to the parts of the
Estuary skin PM4K borrows (keyboard, lists, dialogs).

Same palette as the app icon (scripts/gen-branding.py):
  purples  #12062A (background) #1F0B42 (cards) #2D1259 #3B1A75
  oranges  #FFB547 (light) #FF8A1F (accent) #E5620F (deep)

Plus a cleaner, Apple TV-like look: posters, thumbnails and cards get rounded
corners (a mask on every library image) on top of PM4K's own focus zoom and soft
shadow.
"""
import colorsys
import glob
import os
import re

from PIL import Image, ImageDraw

ACCENT = 'FF8A1F'

# Opaque colours: PM4K/Plex value -> PM4K TV value (RGB, alpha kept).
RGB_MAP = {
    'E5A00D': 'FF8A1F',   # Plex orange -> accent
    'CC7B19': 'E5620F',   # dark orange -> deep orange
    'F9BE03': 'FFB547',   # light orange -> light orange
    '111111': '12062A',   # background
    '0A0A0A': '0C0420',   # darker background
    '1F1F1F': '1F0B42',   # cards / buttons
    '171717': '190936',
    '2D2D2D': '2A1252',
    '282828': '261048',
    '2C2C2C': '2A1252',
    '333333': '2D1259',
    '404040': '3B1A75',
    '555555': '4A2690',
    '595959': '4A2690',
    '666666': '5A3A94',
    '999999': 'B0A4C6',   # secondary text: grey -> lavender
}
# Translucent black overlays become translucent deep purple.
OVERLAY_RGB = ('000000', '0C0420')

TEXT_GLOBS = [
    'resources/skins/Main/1080i/templates/**/*.tpl',
    'resources/skins/Main/1080i/*.xml',
    'lib/colors.py',
    'lib/windows/kodigui.py',
    'lib/templating/context.py',
]

HEX8 = re.compile(r'(?<![0-9A-Za-z#])([0-9A-Fa-f]{2})([0-9A-Fa-f]{6})(?![0-9A-Za-z])')


def _map_colour(m):
    alpha, rgb = m.group(1), m.group(2).upper()
    if rgb in RGB_MAP:
        return alpha + RGB_MAP[rgb]
    if rgb == OVERLAY_RGB[0] and alpha.upper() not in ('FF', '00'):
        return alpha + OVERLAY_RGB[1]
    return m.group(0)


PANEL_BLACK = ('colordiffuse="FF000000">script.plex/white-square.png', 'colordiffuse="FF12062A">script.plex/white-square.png')


def recolour_text(pm4k):
    changed = 0
    for pattern in TEXT_GLOBS:
        for path in glob.glob(os.path.join(pm4k, pattern), recursive=True):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            new = HEX8.sub(_map_colour, text).replace(*PANEL_BLACK)
            if new != text:
                changed += 1
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(new)
    if changed < 10:
        raise RuntimeError('theme: only {} files recoloured, PM4K layout changed?'.format(changed))
    return changed


# Images with Plex orange baked in; their orange is shifted to PM4K TV orange.
ORANGE_IMAGES = [
    'buttons/role-selected.png',
    'home/selected-section.png',
    'home/selected.png',
    'home/type/home-selected.png',
    'indicators/cornerbox.png',
    'indicators/unwatched-rounded.png',
    'indicators/unwatched.png',
    'user_select/admin-icon.png',
    'user_select/backspace.png',
]


def _shift_orange(path):
    target_h = colorsys.rgb_to_hsv(*[int(ACCENT[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])[0]
    im = Image.open(path).convert('RGBA')
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if 0.05 < h < 0.16 and s > 0.35:
                r2, g2, b2 = colorsys.hsv_to_rgb(target_h, min(1.0, s * 1.05), v)
                px[x, y] = (int(r2 * 255), int(g2 * 255), int(b2 * 255), a)
    im.save(path, optimize=True)


def recolour_images(pm4k):
    base = os.path.join(pm4k, 'resources/skins/Main/media/script.plex')
    for rel in ORANGE_IMAGES:
        path = os.path.join(base, rel)
        if not os.path.exists(path):
            raise RuntimeError('theme: image not found: ' + rel)
        _shift_orange(path)


# Rounded corners for library images. Kodi's diffuse texture multiplies the
# image's alpha by the mask, and the mask stretches with the control, so each
# aspect ratio gets its own mask with a radius that looks the same on screen.
MASKS = {
    'pm4ktv-round-poster.png': (244, 361),
    'pm4ktv-round-16x9.png': (356, 200),
    'pm4ktv-round-square.png': (244, 244),
}
RADIUS = 14  # px at the size above


def make_masks(pm4k):
    out = os.path.join(pm4k, 'resources/skins/Main/media/script.plex/masks')
    os.makedirs(out, exist_ok=True)
    for name, (w, h) in MASKS.items():
        s = 4
        im = Image.new('L', (w * s, h * s), 0)
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=RADIUS * s, fill=255)
        im = im.resize((w, h), Image.LANCZOS)
        Image.merge('RGBA', (Image.new('L', (w, h), 255),) * 3 + (im,)).save(os.path.join(out, name), optimize=True)


def round_hub_images(pm4k):
    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/includes')
    kinds = {'poster': 'pm4ktv-round-poster.png', 'ar16x9': 'pm4ktv-round-16x9.png', 'square': 'pm4ktv-round-square.png'}
    done = 0
    for kind, mask in kinds.items():
        for layout in ('hub_itemlayout', 'hub_focusedlayout'):
            path = os.path.join(tdir, '{}_{}.xml.tpl'.format(layout, kind))
            if not os.path.exists(path):
                raise RuntimeError('theme: template not found: ' + path)
            with open(path, encoding='utf-8') as f:
                text = f.read()
            diffuse = 'diffuse="script.plex/masks/{}"'.format(mask)
            new = text
            # The artwork, its fallback and the grey placeholder behind it.
            new = new.replace('<texture background="true">$INFO[ListItem.Thumb]</texture>',
                              '<texture background="true" {}>$INFO[ListItem.Thumb]</texture>'.format(diffuse))
            new = new.replace('<texture>$INFO[ListItem.Property(thumb.fallback)]</texture>',
                              '<texture {}>$INFO[ListItem.Property(thumb.fallback)]</texture>'.format(diffuse))
            new = re.sub(r'<texture colordiffuse="([0-9A-Fa-f]{8})">script\.plex/white-square\.png</texture>',
                         r'<texture colordiffuse="\1" ' + diffuse + r'>script.plex/white-square.png</texture>', new)
            if new == text:
                raise RuntimeError('theme: nothing to round in ' + os.path.basename(path))
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
            done += 1
    return done


ESTUARY_COLOURS = {
    'primary_background': 'FF2D1259',
    'secondary_background': '33FF8A1F',
    'dialog_tint': 'FF1F0B42',
    'background': 'FF12062A',
    'grey': 'FFB0A4C6',
    'button_focus': 'FFFF8A1F',
    'button_alt_focus': '80FF8A1F',
    'selected': 'FFFFB547',
}


def estuary(kodi):
    path = os.path.join(kodi, 'addons/skin.estuary/colors/defaults.xml')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for name, value in ESTUARY_COLOURS.items():
        text, n = re.subn(r'(<color name="{}">)[0-9A-Fa-f]{{8}}(</color>)'.format(name), r'\g<1>{}\2'.format(value), text)
        if n != 1:
            raise RuntimeError('theme: Estuary colour {} not found'.format(name))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def backgrounds(pm4k):
    """PM4K's plain backgrounds (no artwork available): the icon's purple
    gradient with a soft light top-left, instead of black / Plex brown."""
    import math
    w, h = 1920, 1080
    top, mid, bottom = (0x3B, 0x1A, 0x75), (0x1F, 0x0B, 0x42), (0x12, 0x06, 0x2A)
    small = Image.new('RGB', (192, 108))
    px = small.load()
    for y in range(108):
        for x in range(192):
            t = min(1.0, max(0.0, (y / 108.0) * 0.85 + (x / 192.0) * 0.15))
            a, b, u = (top, mid, t / 0.55) if t < 0.55 else (mid, bottom, (t - 0.55) / 0.45)
            c = [a[i] + (b[i] - a[i]) * u for i in range(3)]
            d = math.hypot((x / 192.0 - 0.3) / 0.75, (y / 108.0 - 0.12) / 0.75)
            glow = max(0.0, 1.0 - d) * 0.10
            px[x, y] = tuple(int(min(255, c[i] + (255 - c[i]) * glow)) for i in range(3))
    big = small.resize((w, h), Image.BICUBIC)
    out = os.path.join(pm4k, 'resources/skins/Main/media/script.plex/home')
    for name in ('background-fallback.png', 'background-fallback_black.png'):
        path = os.path.join(out, name)
        if not os.path.exists(path):
            raise RuntimeError('theme: background not found: ' + name)
        try:
            import imagequant
            imagequant.quantize_pil_image(big.convert('RGBA'), dithering_level=1.0, max_colors=256).save(path, optimize=True)
        except ImportError:
            big.save(path, optimize=True)


def apply(kodi, pm4k):
    recolour_text(pm4k)
    backgrounds(pm4k)
    recolour_images(pm4k)
    make_masks(pm4k)
    round_hub_images(pm4k)
    estuary(kodi)

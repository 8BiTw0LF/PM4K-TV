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


IMAGE_CONTROL = re.compile(r'<control type="image"[^>]*>.*?</control>', re.S)
ARTWORK = re.compile(r'<texture([^>]*)>(\$INFO\[(?:(?:Container\(\d+\)\.)?ListItem\.(?:Thumb|Art\([^)]*\)|Property\(thumb[^)]*\))|Window\.Property\((?:thumb|preview)\))\])</texture>')
SIZE = re.compile(r'<(width|height)>\s*(?:\{\{\s*vscale\()?\s*([0-9.]+)')


def _mask_for(w, h):
    r = w / h
    if r < 0.85:
        return 'pm4ktv-round-poster.png'
    if r <= 1.2:
        return 'pm4ktv-round-square.png'
    return 'pm4ktv-round-16x9.png'


PLACEHOLDER = re.compile(r'<texture([^>]*)>(script\.plex/(?:thumb_fallbacks/[^<]+|white-square\.png))</texture>')


def round_artwork(pm4k):
    """Rounded corners for every poster, thumbnail and card in every PM4K
    window (home hubs, libraries, seasons, episodes, pre-play, playlists...).
    Full-screen artwork (backgrounds) and tiny icons are left alone. Masked
    images use aspectratio stretch: with `scale` Kodi crops the image but not
    the mask, which rounded only one side."""
    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates')
    total = 0
    for path in glob.glob(os.path.join(tdir, '**/*.tpl'), recursive=True):
        with open(path, encoding='utf-8') as f:
            text = f.read()

        def fix(m):
            nonlocal total
            block = m.group(0)
            art = ARTWORK.search(block)
            if not art or 'diffuse=' in art.group(1) or '<control type="image"' in block[1:]:
                return block
            sizes = dict((k, float(v)) for k, v in SIZE.findall(block))
            w, h = sizes.get('width'), sizes.get('height')
            if not w or not h or w >= 1000 or min(w, h) < 60:
                return block
            mask = _mask_for(w, h)
            block = block.replace(art.group(0), '<texture{} diffuse="script.plex/masks/{}">{}</texture>'.format(
                art.group(1), mask, art.group(2)), 1)
            block = block.replace('<aspectratio>scale</aspectratio>', '<aspectratio>stretch</aspectratio>')
            total += 1
            return block

        new = IMAGE_CONTROL.sub(fix, text)

        # Placeholders drawn under rounded artwork (fallback posters, dark
        # squares) get the same mask, or their square corners show around it.
        rounded = set()
        for m in IMAGE_CONTROL.finditer(new):
            if 'diffuse="script.plex/masks/pm4ktv-round-' in m.group(0):
                sz = dict(SIZE.findall(m.group(0)))
                rounded.add((sz.get('width'), sz.get('height')))

        def placeholder(m):
            nonlocal total
            block = m.group(0)
            if '<control type="image"' in block[1:]:
                return block
            tex = PLACEHOLDER.search(block)
            if not tex or ' diffuse=' in tex.group(1):
                return block
            sz = dict(SIZE.findall(block))
            try:
                w, h = float(sz.get('width')), float(sz.get('height'))
            except (TypeError, ValueError):
                return block
            if w >= 1000 or min(w, h) < 60:
                return block
            if 'thumb_fallbacks' not in tex.group(2) and (sz.get('width'), sz.get('height')) not in rounded:
                return block
            total += 1
            block = block.replace(tex.group(0), '<texture{} diffuse="script.plex/masks/{}">{}</texture>'.format(
                tex.group(1), _mask_for(w, h), tex.group(2)), 1)
            return block.replace('<aspectratio>scale</aspectratio>', '<aspectratio>stretch</aspectratio>')

        new = IMAGE_CONTROL.sub(placeholder, new)
        # Grey placeholders behind hub artwork follow the same shape.
        if os.path.basename(path).startswith('hub_'):
            kind = 'poster' if 'poster' in path else '16x9' if 'ar16x9' in path else 'square'
            new = re.sub(r'<texture colordiffuse="([0-9A-Fa-f]{8})">script\.plex/white-square\.png</texture>',
                         r'<texture colordiffuse="\1" diffuse="script.plex/masks/pm4ktv-round-' + kind + r'.png">'
                         r'script.plex/white-square.png</texture>', new)
        if new != text:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
    if total < 20:
        raise RuntimeError('theme: only {} artwork images rounded, PM4K layout changed?'.format(total))
    return total


def focus_ring(pm4k):
    """PM4K's focus frame (home/selected.png, a square orange outline drawn 5 px
    around the focused item) becomes a rounded ring that follows the rounded
    artwork. Drawn larger and 9-sliced with a wider border so corners keep shape."""
    s = 4
    size, ring, radius = 64, 5, RADIUS + 5
    im = Image.new('RGBA', (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rgb = tuple(int(ACCENT[i:i + 2], 16) for i in (0, 2, 4))
    d.rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=radius * s, fill=rgb + (255,))
    d.rounded_rectangle([ring * s, ring * s, (size - ring) * s - 1, (size - ring) * s - 1],
                        radius=(radius - ring) * s, fill=(0, 0, 0, 0))
    im = im.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(pm4k, 'resources/skins/Main/media/script.plex/home/selected.png'), optimize=True)

    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates')
    n = 0
    for path in glob.glob(os.path.join(tdir, '**/*.tpl'), recursive=True):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        new = text.replace('<texture border="10">script.plex/home/selected.png</texture>',
                           '<texture border="22">script.plex/home/selected.png</texture>')
        if new != text:
            n += new.count('border="22">script.plex/home/selected.png')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
    if n < 10:
        raise RuntimeError('theme: focus frame found only {} times'.format(n))


def rounded_corner_badge(pm4k):
    """The orange 'unwatched' corner marks sit in the artwork's top-right corner:
    round their outer corner like the artwork so they don't stick out."""
    for name in ('cornerbox.png', 'unwatched.png', 'unwatched-rounded.png'):
        _round_top_right(os.path.join(pm4k, 'resources/skins/Main/media/script.plex/indicators', name))


def _round_top_right(path):
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    s = 4
    r = int(round(RADIUS * w / 48.0))  # drawn ~48 px wide on a 244 px poster
    mask = Image.new('L', (w * s, h * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([-w * s, 0, w * s - 1, 2 * h * s], radius=r * s, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    alpha = Image.composite(im.getchannel('A'), Image.new('L', (w, h), 0), mask)
    im.putalpha(alpha)
    im.save(path, optimize=True)


def indicators(pm4k):
    """Watched / unwatched-count boxes (all indicator styles) sit in the
    artwork's top-right corner: give them a rounded outer corner that follows
    the artwork and a soft inner corner, in the same purple as the score badge."""
    s, size, outer, inner = 8, 32, 10, 6
    big = Image.new('L', (size * s, size * s), 0)
    d = ImageDraw.Draw(big)
    # top-right corner follows the artwork, bottom-left is soft, the rest square
    d.rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=outer * s, fill=255,
                        corners=(False, True, False, False))
    mask2 = Image.new('L', (size * s, size * s), 0)
    ImageDraw.Draw(mask2).rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=inner * s, fill=255,
                                            corners=(False, False, False, True))
    from PIL import ImageChops
    alpha = ImageChops.multiply(big, mask2).resize((size, size), Image.LANCZOS)
    Image.merge('RGBA', (Image.new('L', (size, size), 255),) * 3 + (alpha,)).save(
        os.path.join(pm4k, 'resources/skins/Main/media/script.plex/pm4ktv-indicator.png'), optimize=True)

    path = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/includes/watched_indicator.xml.tpl')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    old_mod = '<texture>{{ wbg|default("script.plex/white-square-bl-rounded_w.png") }}</texture>'
    old_cls = '<texture>script.plex/white-square.png</texture>'
    if text.count(old_mod) != 3 or text.count(old_cls) != 2:
        raise RuntimeError('theme: watched_indicator.xml.tpl layout changed')
    text = text.replace(old_mod, '<texture border="10">{{ wbg|default("script.plex/pm4ktv-indicator.png") }}</texture>')
    text = text.replace(old_cls, '<texture border="10">script.plex/pm4ktv-indicator.png</texture>')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)

    # modern indicators: purple box like the score badge (classic keeps orange)
    path = os.path.join(pm4k, 'lib/templating/context.py')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for key in ('watched_bg', 'unwatched_count_bg'):
        old = '"{}": "CC0C0420"'.format(key)
        if text.count(old) != 1:
            raise RuntimeError('theme: modern indicator colour {} not found'.format(key))
        text = text.replace(old, '"{}": "D90C0420"'.format(key))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def button_colours(pm4k):
    """Every player button theme looks alike: orange buttons that turn white
    when focused (Modern already does this, Classic and Modern (colored)
    coloured the focused button orange instead)."""
    path = os.path.join(pm4k, 'lib/templating/context.py')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    old = '"focusColor": None,\n                "noFocusColor": None'
    if text.count(old) != 1:
        raise RuntimeError('theme: base button colours not found in context.py')
    text = text.replace(old, '"focusColor": "FFFFFFFF",\n                "noFocusColor": "E6FF8A1F"')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def rounded_panels(pm4k):
    """Tiles and panels drawn with PM4K's rounded square (radius ~4 px) get a
    rounder one that matches the artwork, e.g. the section tiles on Home.
    Small things (buttons, pills, progress bars) keep the original."""
    s = 4
    size, radius = 100, RADIUS + 2
    im = Image.new('L', (size * s, size * s), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size * s - 1, size * s - 1], radius=radius * s, fill=255)
    im = im.resize((size, size), Image.LANCZOS)
    Image.merge('RGBA', (Image.new('L', (size, size), 255),) * 3 + (im,)).save(
        os.path.join(pm4k, 'resources/skins/Main/media/script.plex/pm4ktv-rounded.png'), optimize=True)

    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates')
    total = 0
    for path in glob.glob(os.path.join(tdir, '**/*.tpl'), recursive=True):
        with open(path, encoding='utf-8') as f:
            text = f.read()

        def fix(m):
            nonlocal total
            block = m.group(0)
            if 'border="10">script.plex/white-square-rounded.png</texture>' not in block:
                return block
            sizes = dict((k, float(v)) for k, v in SIZE.findall(block))
            if min(sizes.get('width', 0), sizes.get('height', 0)) < 60:
                return block
            total += 1
            return block.replace('border="10">script.plex/white-square-rounded.png</texture>',
                                 'border="{}">script.plex/pm4ktv-rounded.png</texture>'.format(radius + 2))

        new = IMAGE_CONTROL.sub(fix, text)
        if new != text:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
    if total < 4:
        raise RuntimeError('theme: only {} rounded panels found'.format(total))




def imdb_badges(pm4k):
    """One score in the bottom-left corner of every poster (IMDb, else Rotten
    Tomatoes, TMDb, TVDb...). kodigui.ManagedListItem sets
    ListItem.Property(pm4ktv.score) to the finished badge text (pm4k_patches)."""
    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates')
    posval = re.compile(r'<(posx|posy)>\s*([^<]+?)\s*</(?:posx|posy)>')
    total = 0
    for path in glob.glob(os.path.join(tdir, '**/*.tpl'), recursive=True):
        with open(path, encoding='utf-8') as f:
            text = f.read()

        def fix(m):
            nonlocal total
            block = m.group(0)
            if 'pm4ktv-round-poster.png">$INFO[ListItem.Thumb]' not in block:
                return block
            sizes = dict((k, float(v)) for k, v in SIZE.findall(block))
            w, h = sizes.get('width'), sizes.get('height')
            if not w or not h or w < 150:
                return block
            pos = dict(posval.findall(block))
            scale = w / 244.0
            bw, bh, margin = int(round(112 * scale)), round(32 * scale), round(8 * scale)
            hv = 'vscale(' in block.split('<height>')[1].split('</height>')[0]
            y = h - bh - margin
            ytxt = '{{{{ vscale({}) }}}}'.format(y) if hv else str(int(y))
            hb = '{{{{ vscale({}) }}}}'.format(bh) if hv else str(int(bh))
            isz = int(round(bh * 0.72))
            iw, ix = int(round(isz * 1.3)), int(margin) + int(round(10 * scale))
            iyv = y + (bh - isz) / 2.0
            iy = '{{{{ vscale({}) }}}}'.format(iyv) if hv else str(int(iyv))
            ih = '{{{{ vscale({}) }}}}'.format(isz) if hv else str(isz)
            badge = (
                '\n<control type="group">'
                '<visible>!String.IsEmpty(ListItem.Property(pm4ktv.score))</visible>'
                '<posx>{px}</posx><posy>{py}</posy>'
                '<control type="image"><posx>{m}</posx><posy>{y}</posy><width>{bw}</width><height>{bh}</height>'
                '<texture colordiffuse="D90C0420" border="8">script.plex/white-square-rounded.png</texture></control>'
                '<control type="label"><visible>String.IsEmpty(ListItem.Property(pm4ktv.score_icon))</visible>'
                '<posx>{m}</posx><posy>{y}</posy><width>{bw}</width><height>{bh}</height>'
                '<font>font10</font><align>center</align><aligny>center</aligny><textcolor>FFFFFFFF</textcolor>'
                '<label>$INFO[ListItem.Property(pm4ktv.score)]</label></control>'
                # Rotten Tomatoes: tomato (critics) or popcorn (audience) icon + percentage
                '<control type="image"><visible>!String.IsEmpty(ListItem.Property(pm4ktv.score_icon))</visible>'
                '<posx>{ix}</posx><posy>{iy}</posy><width>{iw}</width><height>{ih}</height><aspectratio>keep</aspectratio>'
                '<texture>$INFO[ListItem.Property(pm4ktv.score_icon)]</texture></control>'
                '<control type="label"><visible>!String.IsEmpty(ListItem.Property(pm4ktv.score_icon))</visible>'
                '<posx>{lx}</posx><posy>{y}</posy><width>{lw}</width><height>{bh}</height>'
                '<font>font10</font><align>center</align><aligny>center</aligny><textcolor>FFFFFFFF</textcolor>'
                '<label>$INFO[ListItem.Property(pm4ktv.score)]</label></control>'
                '</control>'
            ).format(px=pos.get('posx', '0'), py=pos.get('posy', '0'), m=int(margin), y=ytxt, bw=bw, bh=hb,
                     ix=ix, iy=iy, iw=iw, ih=ih, lx=ix + iw, lw=int(margin) + bw - (ix + iw))
            total += 1
            return block + badge

        new = IMAGE_CONTROL.sub(fix, text)
        if new != text:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
    if total < 6:
        raise RuntimeError('theme: only {} poster images got an IMDb badge'.format(total))


def orange_controls(pm4k):
    """Player and detail-screen buttons: orange icons (white + zoom when
    focused). Player OSD text: orange."""
    path = os.path.join(pm4k, 'lib/templating/context.py')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    old = '"useFocusColor": False,\n                "zoomPlayButton": True,\n                "noFocusColor": "88FFFFFF"'
    if text.count(old) != 1:
        raise RuntimeError('theme: modern button colours not found in context.py')
    text = text.replace(old, '"useFocusColor": False,\n                "zoomPlayButton": True,\n                "noFocusColor": "E6FF8A1F"')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)

    path = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-seek_dialog.xml.tpl')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    new = text.replace('<textcolor>FFFFFFFF</textcolor>', '<textcolor>FF{}</textcolor>'.format(ACCENT))
    new = new.replace('<textcolor>A0FFFFFF</textcolor>', '<textcolor>D9FFB547</textcolor>')
    if new.count('<textcolor>FF{}</textcolor>'.format(ACCENT)) < 5:
        raise RuntimeError('theme: player OSD labels not found')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new)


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
    round_artwork(pm4k)
    imdb_badges(pm4k)
    rounded_panels(pm4k)
    orange_controls(pm4k)
    focus_ring(pm4k)
    rounded_corner_badge(pm4k)
    indicators(pm4k)
    button_colours(pm4k)
    estuary(kodi)

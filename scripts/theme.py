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
    '222222': '1F0B42',
    '323232': '261048',   # option dialogs
    '606060': '5A3A94',
    '777777': '7A5FB0',
    '999999': 'B0A4C6',   # secondary text: grey -> lavender
    '9B9B9B': 'B0A4C6',
    'A0A0A0': 'B0A4C6',
    'AAAAAA': 'B0A4C6',
    'BBBBBB': 'C9BFDB',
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


def _templates(pm4k):
    tdir = os.path.join(pm4k, 'resources/skins/Main/1080i/templates')
    return sorted(glob.glob(os.path.join(tdir, '**/*.tpl'), recursive=True))


def _media(pm4k, *parts):
    return os.path.join(pm4k, 'resources/skins/Main/media/script.plex', *parts)


def _edit(path, change):
    """Rewrite a text file with change(text); returns True when it changed."""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    new = change(text)
    if new != text:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(new)
    return new != text


def _shape(size, radius, corners=(True, True, True, True)):
    """Antialiased rounded rectangle as an 'L' mask. corners: tl, tr, br, bl."""
    s = 4
    w, h = size
    im = Image.new('L', (w * s, h * s), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=radius * s, fill=255, corners=corners)
    return im.resize((w, h), Image.LANCZOS)


def _save_white(mask, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    white = Image.new('L', mask.size, 255)
    Image.merge('RGBA', (white, white, white, mask)).save(path, optimize=True)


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
# image's alpha by the mask and stretches the mask to the control, so every
# control size gets its own mask: that way all corners have the same radius.
RADIUS = 14


def _mask(pm4k, w, h, corners=(True, True, True, True)):
    name = 'pm4ktv-round-{}x{}{}.png'.format(int(round(w)), int(round(h)), '' if all(corners) else '-top')
    path = _media(pm4k, 'masks', name)
    if not os.path.exists(path):
        _save_white(_shape((int(round(w)), int(round(h))), RADIUS, corners), path)
    return 'script.plex/masks/' + name


IMAGE_CONTROL = re.compile(r'<control type="image"[^>]*>.*?</control>', re.S)
ARTWORK = re.compile(r'<texture([^>]*)>(\$INFO\[(?:(?:Container\(\d+\)\.)?ListItem\.(?:Thumb|Art\([^)]*\)|Property\(thumb[^)]*\))|Window\.Property\((?:thumb|preview)\))\])</texture>')
SIZE = re.compile(r'<(width|height)>\s*(?:\{\{\s*vscale\()?\s*([0-9.]+)')


# The picture is cropped to fill its control (old 4:3 episodes in a 16:9 card)
# while the mask keeps following the control, not the cropped picture.
ASPECT = '<aspectratio>scale</aspectratio>'
ASPECT_MASKED = '<aspectratio scalediffuse="false">scale</aspectratio>'


PLACEHOLDER = re.compile(r'<texture([^>]*)>(script\.plex/(?:thumb_fallbacks/[^<]+|white-square\.png))</texture>')


def _px(block):
    """(width, height) of a control, or None when they are not plain numbers."""
    sz = dict(SIZE.findall(block))
    try:
        return float(sz['width']), float(sz['height'])
    except KeyError:
        return None


def round_artwork(pm4k):
    """Rounded corners for every poster, thumbnail and card in every PM4K
    window (home hubs, libraries, seasons, episodes, pre-play, playlists...),
    and for the placeholders drawn under them. Full-screen artwork
    (backgrounds) and tiny icons are left alone."""
    total = [0]

    def masked(block, tex, size):
        total[0] += 1
        block = block.replace(tex.group(0), '<texture{} diffuse="{}">{}</texture>'.format(
            tex.group(1), _mask(pm4k, *size), tex.group(2)), 1)
        return block.replace(ASPECT, ASPECT_MASKED)

    def roundable(block, tex):
        # ' diffuse=', with the space: colordiffuse is fine
        if not tex or ' diffuse=' in tex.group(1) or '<control type="image"' in block[1:]:
            return None
        size = _px(block)
        return size if size and size[0] < 1000 and min(size) >= 60 else None

    for path in _templates(pm4k):
        hub = os.path.basename(path).startswith('hub_')

        def change(text):
            rounded = set()

            def artwork(m):
                tex = ARTWORK.search(m.group(0))
                size = roundable(m.group(0), tex)
                if not size:
                    return m.group(0)
                rounded.add(size)
                return masked(m.group(0), tex, size)

            def placeholder(m):
                tex = PLACEHOLDER.search(m.group(0))
                size = roundable(m.group(0), tex)
                if not size or not (hub or 'white-square' not in tex.group(2) or size in rounded):
                    return m.group(0)
                return masked(m.group(0), tex, size)

            return IMAGE_CONTROL.sub(placeholder, IMAGE_CONTROL.sub(artwork, text))

        _edit(path, change)
    if total[0] < 20:
        raise RuntimeError('theme: only {} artwork images rounded, PM4K layout changed?'.format(total[0]))


def placeholders(pm4k):
    """PM4K's grey pictures for items without artwork, in purple."""
    dark, light = (0x1F, 0x0B, 0x42), (0x5A, 0x3A, 0x94)
    files = [f for f in glob.glob(_media(pm4k, 'thumb_fallbacks', '*.png')) if 'broken-photo.png' not in f]
    if len(files) < 6:
        raise RuntimeError('theme: PM4K placeholder images moved')
    for path in files:
        im = Image.open(path).convert('RGBA')
        grey = im.convert('L')
        bands = [grey.point([int(a + (b - a) * min(1.0, v / 190.0)) for v in range(256)]) for a, b in zip(dark, light)]
        Image.merge('RGBA', bands + [im.getchannel('A')]).save(path, optimize=True)


PROGRESS = re.compile(
    r'(<visible>!String\.IsEmpty\(ListItem\.Property\(progress\)\)</visible>\s*<posx>0</posx>\s*<posy>)'
    r'\{\{ vscale\(([0-9.]+)\) \}\}(</posy>\s*)'
    r'<control type="image">\s*<posx>0</posx>\s*<posy>0</posy>\s*<width>([0-9.]+)</width>\s*'
    r'<height>\{\{ vscale\(([0-9.]+)\) \}\}</height>.*?</control>\s*'
    r'<control type="image">.*?\$INFO\[ListItem\.Property\(progress\)\].*?</control>', re.S)
PROGRESS_LIFT = 14   # the bar floats this far above the artwork's bottom edge


def progress_bars(pm4k):
    """Watch progress on posters and cards: a slim rounded bar floating inside
    the artwork, instead of a square one across its rounded bottom corners."""
    total = [0]

    def bar(m):
        head, y, mid, w, h = m.group(1), float(m.group(2)), m.group(3), float(m.group(4)), float(m.group(5))
        total[0] += 1
        margin, bh = 12, 6
        bw = int(w - 2 * margin)
        top = '{{{{ vscale({}) }}}}'.format(y + h - PROGRESS_LIFT)
        image = ('<control type="image"><posx>{x}</posx><posy>0</posy><width>{w}</width>'
                 '<height>{{{{ vscale({h}) }}}}</height>{tex}</control>')
        name = 'pm4ktv-bar-{}.png'.format(bw)
        if not os.path.exists(_media(pm4k, 'masks', name)):
            _save_white(_shape((bw, bh), bh / 2.0), _media(pm4k, 'masks', name))
        return (head + top + mid
                + image.format(x=margin, w=bw, h=bh, tex='<texture colordiffuse="CC0C0420">script.plex/masks/{}</texture>'.format(name))
                + image.format(x=margin, w=bw, h=bh, tex='<texture colordiffuse="FF{}" diffuse="script.plex/masks/{}">'
                               '$INFO[ListItem.Property(progress)]</texture>'.format(ACCENT, name)))

    for path in _templates(pm4k):
        _edit(path, lambda text: PROGRESS.sub(bar, text))
    if total[0] < 10:
        raise RuntimeError('theme: only {} progress bars found'.format(total[0]))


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



def score_badges(pm4k):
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
            if ' diffuse="script.plex/masks/pm4ktv-round-' not in block or '>$INFO[ListItem.Thumb]</texture>' not in block:
                return block
            sizes = dict((k, float(v)) for k, v in SIZE.findall(block))
            w, h = sizes.get('width'), sizes.get('height')
            if not w or not h or w < 150 or w / h >= 0.85:
                return block
            pos = dict(posval.findall(block))
            scale = max(1.0, w / 244.0)  # the text has one size, so the badge never gets smaller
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
                # clear of the progress bar
                '<animation effect="slide" end="0,-{lift}" time="0" condition="!String.IsEmpty(ListItem.Property(progress))">Conditional</animation>'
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
                     lift=PROGRESS_LIFT, ix=ix, iy=iy, iw=iw, ih=ih, lx=ix + iw, lw=int(margin) + bw - (ix + iw))
            total += 1
            return block + badge

        new = IMAGE_CONTROL.sub(fix, text)
        if new != text:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
    if total < 6:
        raise RuntimeError('theme: only {} poster images got a score badge'.format(total))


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


def menus(pm4k):
    """Drop-down menus and option dialogs: the same rounded corners as the artwork."""
    _save_white(_shape((60, 60), RADIUS, (True, True, False, False)), _media(pm4k, 'pm4ktv-top-rounded.png'))
    n = 0
    for name in ('dropdown', 'dropdown_header', 'options_dialog', 'options_dialog_big', 'settings_select_dialog',
                 'video_settings_dialog'):
        path = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-{}.xml.tpl'.format(name))
        n += _edit(path, lambda t: t.replace(
            'border="10">script.plex/white-square-top-rounded.png', 'border="16">script.plex/pm4ktv-top-rounded.png').replace(
            'border="10">script.plex/white-square-rounded.png', 'border="18">script.plex/pm4ktv-rounded.png'))
    n += _edit(os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-home.xml.tpl'), lambda t: re.sub(
        r'(<texture (?:flipy="true" )?colordiffuse="\w+") border="10">script\.plex/white-square-(top-)?rounded\.png',
        lambda m: m.group(1) + (' border="16">script.plex/pm4ktv-top-rounded.png' if m.group(2)
                                else ' border="18">script.plex/pm4ktv-rounded.png'), t))
    if n != 7:
        raise RuntimeError('theme: PM4K menu templates changed ({} of 7)'.format(n))


def episode_card(pm4k):
    """Episode screen: the still and the button strip under it form one card,
    rounded at the top of the still and the bottom of the strip."""
    path = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-episodes.xml.tpl')

    def change(t):
        full = _mask(pm4k, 656, 369)
        still = 'diffuse="{}">$INFO[Container(400).ListItem.Thumb]'.format(full)
        strip = re.compile(r'<width>657</width>(\s*<height>\{\{ vscale\(104\) \}\}</height>\s*)<texture>script\.plex/white-square\.png</texture>')
        if t.count(still) != 1 or len(strip.findall(t)) != 1:
            raise RuntimeError('theme: episode card layout changed')
        top = _mask(pm4k, 656, 369, (True, True, False, False))
        t = t.replace(still, 'diffuse="{{% if theme.episodes.use_button_bg %}}{}{{% else %}}{}{{% endif %}}">'
                             '$INFO[Container(400).ListItem.Thumb]'.format(top, full))
        return strip.sub(r'<width>656</width>\1<texture flipy="true" border="16">script.plex/pm4ktv-top-rounded.png</texture>', t)

    _edit(path, change)


def player_scrims(pm4k):
    """Player menu: soft gradients behind the title and the controls instead of
    two hard-edged bands across the picture."""
    h = 256
    fade = Image.new('L', (64, h))
    for y in range(h):
        t = 1.0 - y / (h - 1.0)
        fade.paste(int(255 * (t * t * (3 - 2 * t))), (0, y, 64, y + 1))
    _save_white(fade, _media(pm4k, 'pm4ktv-scrim.png'))

    band = re.compile(r'<height>\{\{ vscale\(140\) \}\}</height>(\s*)<texture>script\.plex/white-square\.png</texture>\s*'
                      r'<colordiffuse>A00C0420</colordiffuse>')
    # a little wider than the screen: Kodi blends the outermost pixels of a texture
    band_x = re.compile(r'<posx>0</posx>(\s*<posy>[^\n]*</posy>\s*)<width>1920</width>(\s*)' + band.pattern)
    path = os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-seek_dialog.xml.tpl')

    def change(t):
        if len(band.findall(t)) != 2 or len(band_x.findall(t)) != 2:
            raise RuntimeError('theme: player menu bands not found')
        t = band_x.sub(lambda m: m.group(0).replace('<posx>0<', '<posx>-40<').replace('<width>1920<', '<width>2000<'), t)
        t = band.sub(r'<height>{{ vscale(230) }}</height>\1<texture colordiffuse="E60C0420">script.plex/pm4ktv-scrim.png</texture>', t, 1)
        t = t.replace('<posy>{{ vscale(140) }}r</posy>', '<posy>{{ vscale(330) }}r</posy>', 1)
        return band.sub(r'<height>{{ vscale(330) }}</height>\1<texture flipy="true" colordiffuse="FF0C0420">script.plex/pm4ktv-scrim.png</texture>', t, 1)

    _edit(path, change)


def time_left_tags(pm4k):
    """"30m left" on the big artwork: a floating pill like the scores, clear of
    the rounded corner, instead of a tag squeezed into it."""
    old = 'border="4">script.plex/white-square-bl-rounded.png'
    for name, x in (('episodes', 416), ('pre_play', 107)):
        def change(t):
            place = re.compile(r'<posx>{}</posx>(\s*)<posy>0</posy>(\s*<width>300</width>)'.format(x))
            if len(place.findall(t)) != 1 or t.count(old) != 2:
                raise RuntimeError('theme: time-left tag changed in ' + name)
            t = place.sub(r'<posx>{}</posx>\1<posy>{{{{ vscale(12) }}}}</posy>\2'.format(x - 12), t)
            return t.replace(old, 'border="10">script.plex/white-square-rounded.png')
        _edit(os.path.join(pm4k, 'resources/skins/Main/1080i/templates/script-plex-{}.xml.tpl'.format(name)), change)


ESTUARY_COLOURS = {
    'primary_background': 'FF2D1259',
    'secondary_background': '33FF8A1F',
    'dialog_tint': 'FF1F0B42',
    'background': 'FF12062A',
    'grey': 'FFB0A4C6',
    'button_focus': 'FFFF8A1F',
    'button_alt_focus': '80FF8A1F',
    'selected': 'FFFFE9C7',   # must stay readable on the orange focus bar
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


def estuary_dialogs(kodi):
    """Kodi's own dialogs (questions, lists, keyboard, notifications): rounded
    purple panels with a plain title, without the orange bar and Kodi's logo."""
    skin = os.path.join(kodi, 'addons/skin.estuary')

    def media(name):
        return os.path.join(skin, 'media', name)

    _save_white(_shape((80, 80), 22), media('dialogs/pm4ktv-panel.png'))
    for name, grey, alpha in (('dialogbutton-fo.png', 255, 255), ('dialogbutton-nofo.png', None, 150)):
        path = media('buttons/' + name)   # drawn with a 40 px border; about 10 px of it is empty margin
        old = Image.open(path).convert('RGBA')
        box = old.getchannel('A').point(lambda v: 255 if v > 60 else 0).getbbox()
        shape = Image.new('L', old.size, 0)
        shape.paste(_shape((box[2] - box[0], box[3] - box[1]), 14), box[:2])
        rgb = (grey,) * 3 if grey else (0x0C, 0x04, 0x20)
        im = Image.new('RGBA', old.size, rgb + (0,))
        im.putalpha(shape.point(lambda v: v * alpha // 255))
        im.save(path, optimize=True)

    def swap(name, pairs):
        def change(t):
            for old, new in pairs:
                if t.count(old) != 1:
                    raise RuntimeError('theme: Estuary {} changed: {}'.format(name, old.strip()[:60]))
                t = t.replace(old, new)
            return t
        _edit(os.path.join(skin, 'xml', name), change)

    swap('Includes.xml', [
        ('<texture colordiffuse="dialog_tint">colors/white.png</texture>',
         '<texture colordiffuse="dialog_tint" border="24">dialogs/pm4ktv-panel.png</texture>'),
        ('<texture colordiffuse="button_focus" border="2">colors/white70.png</texture>', '<texture />'),
        ('<textureradiooffnofocus colordiffuse="EEFFFFFF">special://xbmc/media/vendor_icon.png</textureradiooffnofocus>',
         '<textureradiooffnofocus />'),
        ('<textureradioonnofocus colordiffuse="EEFFFFFF">special://xbmc/media/vendor_icon.png</textureradioonnofocus>',
         '<textureradioonnofocus />'),
    ])
    shadow = ('\t\t\t\t<texture>dialogs/dialog-bg-nobo.png</texture>\n'
              '\t\t\t\t<bordertexture border="21" infill="false">overlays/shadow.png</bordertexture>\n'
              '\t\t\t\t<bordersize>20</bordersize>\n')
    swap('DialogNotification.xml', [
        ('<right>0</right>', '<right>30</right>'),
        (shadow, '\t\t\t\t<texture colordiffuse="F21F0B42" border="24">dialogs/pm4ktv-panel.png</texture>\n'),
    ])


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
    placeholders(pm4k)
    round_artwork(pm4k)
    progress_bars(pm4k)
    score_badges(pm4k)
    rounded_panels(pm4k)
    menus(pm4k)
    episode_card(pm4k)
    time_left_tags(pm4k)
    orange_controls(pm4k)
    player_scrims(pm4k)
    focus_ring(pm4k)
    rounded_corner_badge(pm4k)
    indicators(pm4k)
    button_colours(pm4k)
    estuary(kodi)
    estuary_dialogs(kodi)

#!/usr/bin/env python3
"""
Generates the PM4K TV icons, TV banner and splash screens (design "D: the
continue ring": an orange progress ring around a play button on deep purple)
into branding/overlay/, laid out like the Kodi source tree so prepare.py can
copy it over. Rendered with headless Chromium (Playwright) so SVG filters and
the Plus Jakarta Sans wordmark come out exactly as designed.

    pip install playwright imagequant pillow && python3 -m playwright install chromium
    python3 scripts/gen-branding.py

Commit the PNGs afterwards; CI does not run this.
"""
import base64
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'branding', 'overlay')
FONT = os.path.join(ROOT, 'branding', 'fonts', 'PlusJakartaSans-ExtraBold.ttf')

P1, P2, P3 = '#3B1A75', '#1F0B42', '#12062A'   # purple: light, mid, deep
O1, O2 = '#FFB547', '#FF6A13'                     # orange: light, deep
CREAM = '#FFF1DC'

DEFS = f'''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="{P1}"/><stop offset="0.55" stop-color="{P2}"/><stop offset="1" stop-color="{P3}"/></linearGradient>
<radialGradient id="lt" cx="0.3" cy="0.12" r="0.75"><stop offset="0" stop-color="#fff" stop-opacity="0.22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<linearGradient id="or" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{O1}"/><stop offset="1" stop-color="{O2}"/></linearGradient>
<filter id="sh" x="-40%" y="-40%" width="180%" height="180%"><feDropShadow dx="0" dy="3" stdDeviation="2.6" flood-color="#07010F" flood-opacity="0.65"/><feDropShadow dx="0" dy="0" stdDeviation="5" flood-color="{O2}" flood-opacity="0.42"/></filter>
<filter id="ss" x="-40%" y="-40%" width="180%" height="180%"><feDropShadow dx="0" dy="2.5" stdDeviation="2.2" flood-color="#07010F" flood-opacity="0.7"/></filter>
</defs>'''

# The mark, in a 100x100 box.
MARK = (f'<circle cx="50" cy="50" r="27" fill="none" stroke="#fff" stroke-opacity="0.10" stroke-width="7"/>'
        f'<circle cx="50" cy="50" r="27" fill="none" stroke="url(#or)" stroke-width="7" stroke-linecap="round" '
        f'stroke-dasharray="127 170" transform="rotate(-90 50 50)" filter="url(#sh)"/>'
        f'<path d="M45 40 L61 50 L45 60 Z" fill="{CREAM}" stroke="{CREAM}" stroke-width="5" stroke-linejoin="round" filter="url(#ss)"/>')

# Notification icon: Android wants a white silhouette on transparent.
MARK_WHITE = ('<circle cx="50" cy="50" r="34" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" '
              'stroke-dasharray="160 214" transform="rotate(-90 50 50)"/>'
              '<path d="M43 36 L64 50 L43 64 Z" fill="#fff" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>')


def icon_svg(rounded=True):
    rx = 22 if rounded else 0
    edge = ('<rect x="0.6" y="0.6" width="98.8" height="98.8" rx="21.5" fill="none" stroke="#fff" '
            'stroke-opacity="0.10" stroke-width="1.2"/>') if rounded else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100%" height="100%">{DEFS}'
            f'<rect width="100" height="100" rx="{rx}" fill="url(#bg)"/><rect width="100" height="100" rx="{rx}" fill="url(#lt)"/>'
            f'{edge}{MARK}</svg>')


def wide_svg():
    # 16:9, full bleed (Android TV rounds the banner corners itself).
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90" width="100%" height="100%">{DEFS}'
            f'<rect width="160" height="90" fill="url(#bg)"/><rect width="160" height="90" fill="url(#lt)"/>'
            f'<g transform="translate(8 18) scale(0.56)">{MARK}</g>'
            f'<text x="62" y="51.5" font-family="PJS" font-weight="800" font-size="17" fill="#F7F2FF" '
            f'letter-spacing="-0.3" filter="url(#ss)">PM4K<tspan fill="url(#or)" dx="3.5">TV</tspan></text></svg>')


def spinner_svg():
    # Loading indicator for the startup screen: the mark's orange arc alone.
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100%" height="100%">{DEFS}'
            f'<circle cx="50" cy="50" r="38" fill="none" stroke="#fff" stroke-opacity="0.12" stroke-width="9"/>'
            f'<circle cx="50" cy="50" r="38" fill="none" stroke="url(#or)" stroke-width="9" stroke-linecap="round" '
            f'stroke-dasharray="90 149" transform="rotate(-90 50 50)"/></svg>')


def notif_svg():
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100%" height="100%">{MARK_WHITE}</svg>'


def render(page, svg, w, h, rel, transparent=True):
    font = base64.b64encode(open(FONT, 'rb').read()).decode()
    html = (f'<html><head><style>@font-face{{font-family:PJS;src:url(data:font/ttf;base64,{font})}}'
            f'html,body{{margin:0;background:transparent}}div{{width:{w}px;height:{h}px}}</style></head>'
            f'<body><div>{svg}</div></body></html>')
    page.set_viewport_size({'width': w, 'height': h})
    page.set_content(html)
    page.evaluate('document.fonts.ready')
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if rel.endswith('.jpg'):
        page.screenshot(path=path, type='jpeg', quality=92)
    else:
        page.screenshot(path=path, omit_background=transparent)
        if not transparent and w * h > 200000:
            # Big opaque gradients (the launch screen is copied into the APK
            # three times): libimagequant's 256 dithered colours look the same
            # and are ~10x smaller than the full-colour PNG.
            import imagequant
            from PIL import Image
            img = imagequant.quantize_pil_image(Image.open(path).convert('RGBA'), dithering_level=1.0, max_colors=256)
            img.save(path, optimize=True)
    print('wrote', rel, os.path.getsize(path))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=1)
        for name, size in {'ldpi': 36, 'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
            render(page, icon_svg(), size, size, 'tools/android/packaging/media/drawable-{}/ic_launcher.png'.format(name))
        render(page, icon_svg(), 512, 512, 'tools/android/packaging/media/playstore.png')
        render(page, wide_svg(), 320, 180, 'tools/android/packaging/media/drawable-xhdpi/banner.png', transparent=False)
        render(page, notif_svg(), 36, 36, 'tools/android/packaging/xbmc/res/drawable/notif_icon.png')
        render(page, wide_svg(), 1920, 1080, 'media/applaunch_screen.png', transparent=False)
        render(page, wide_svg(), 1920, 1080, 'media/splash.jpg')
        render(page, wide_svg(), 320, 180, 'media/banner.png', transparent=False)
        render(page, spinner_svg(), 96, 96, 'media/pm4ktv-spinner.png')
        for size in (16, 32, 48, 80, 120, 256):
            render(page, icon_svg(rounded=False), size, size, 'media/icon{0}x{0}.png'.format(size), transparent=False)
        browser.close()


if __name__ == '__main__':
    main()

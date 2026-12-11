#!/usr/bin/env python3
"""
Turns a clean Kodi checkout into the PM4K-TV source tree.

    scripts/prepare.py --kodi SRC/kodi --pm4k SRC/pm4k --modules SRC/repo-scripts

Every step checks that the thing it changes actually exists, so a Kodi bump that
moves something fails here loudly instead of silently building a fat APK.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kiosk_ui  # noqa: E402
import pm4k_patches  # noqa: E402
import theme  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, 'config')

BRANDING = {
    'APP_NAME': 'PM4KTV',
    'COMPANY_NAME': 'PM4K-TV',
    'DEV_NAME': 'PM4K-TV',
    'ABOUT_WEBSITE': 'https://github.com/8BiTw0LF/pm4k-tv',
    'FORUM_WEBSITE': 'https://github.com/8BiTw0LF/pm4k-tv/issues',
    'DOCS_WEBSITE': 'https://github.com/8BiTw0LF/pm4k-tv',
    'WEBSITE': 'https://github.com/8BiTw0LF/pm4k-tv',
    'APP_PACKAGE': 'org.pm4ktv.client',
}
APP_LABEL = 'PM4K TV'

PYTHON_MODULES = [
    'script.module.requests',
    'script.module.urllib3',
    'script.module.idna',
    'script.module.chardet',
    'script.module.certifi',
    'script.module.six',
    'script.module.kodi-six',
]


def die(msg):
    sys.exit('prepare.py: ERROR: ' + msg)


def step(msg):
    print('==> ' + msg, flush=True)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def list_file(name):
    out = []
    for line in read(os.path.join(CONFIG, name)).splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            out.append(line)
    return out


# --------------------------------------------------------------------------- steps

def brand(kodi):
    step('branding: version.txt')
    path = os.path.join(kodi, 'version.txt')
    text = read(path)
    for key, value in BRANDING.items():
        text, n = re.subn(r'^{} .*$'.format(key), '{} {}'.format(key, value), text, flags=re.M)
        if n != 1:
            die('version.txt: key {} not found'.format(key))
    write(path, text)

    step('branding: Android app label')
    path = os.path.join(kodi, 'tools/android/packaging/xbmc/strings.xml.in')
    text = read(path)
    new = text.replace('<string name="app_name">@APP_NAME@</string>',
                       '<string name="app_name">{}</string>'.format(APP_LABEL))
    if new == text:
        die('strings.xml.in: app_name line not found')
    write(path, new)

    step('branding: icons, banner, splash')
    overlay = os.path.join(ROOT, 'branding', 'overlay')
    for src in glob.glob(os.path.join(overlay, '**', '*'), recursive=True):
        if os.path.isdir(src):
            continue
        rel = os.path.relpath(src, overlay)
        dst = os.path.join(kodi, rel)
        if not os.path.exists(dst) and not os.path.basename(rel).startswith('pm4ktv-'):
            die('branding target does not exist in Kodi tree: ' + rel)
        shutil.copyfile(src, dst)


def slim_depends(kodi):
    step('depends: excluding unused libraries')
    path = os.path.join(kodi, 'tools/depends/target/Makefile')
    text = read(path)
    excludes = list_file('depends-exclude.txt')
    for dep in excludes:
        if not os.path.isdir(os.path.join(kodi, 'tools/depends/target', dep)):
            die('depends target not found: ' + dep)
    anchor = '  DEPENDS += dummy-libxbmc libdovi libuuid\n'
    if anchor not in text:
        die('tools/depends/target/Makefile: android block anchor not found')
    text = text.replace(anchor, anchor + '  # PM4K-TV\n  EXCLUDED_DEPENDS += ' + ' '.join(excludes) + '\n')
    write(path, text)


def env_file(name):
    out = {}
    for line in read(os.path.join(CONFIG, name)).splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            k, v = line.split('=', 1)
            out[k.strip()] = v.strip()
    return out


def depends_flags(kodi):
    flags = env_file('depends-flags.env')

    step('depends: size-optimised compiler/linker flags')
    path = os.path.join(kodi, 'tools/depends/configure.ac')
    text = read(path)
    old_c = 'platform_cflags="-DANDROID -fexceptions -funwind-tables -fstack-protector-strong -no-canonical-prefixes -fPIC -DPIC"\n'
    old_l = 'platform_ldflags="-Wl,--exclude-libs,libgcc.a -Wl,--exclude-libs,libatomic.a -L$prefix/$deps_dir/lib/android-$use_ndk_api"\n'
    for old in (old_c, old_l):
        if text.count(old) != 1:
            die('configure.ac: android flags anchor not found')
    text = text.replace(old_c, old_c[:-2] + ' ' + flags['EXTRA_CFLAGS'] + '"\n')
    text = text.replace(old_l, old_l[:-2] + ' ' + flags['EXTRA_LDFLAGS'] + '"\n')
    write(path, text)

    step('depends: FFmpeg without muxers and unused encoders')
    path = os.path.join(kodi, 'tools/depends/target/ffmpeg/Makefile')
    text = read(path)
    anchor = 'include FFMPEG-VERSION\n'
    if anchor not in text:
        die('ffmpeg Makefile: anchor not found')
    write(path, text.replace(anchor, anchor + '# PM4K-TV\nFFMPEG_CONFIGURE_OPTIONS += ' + flags['FFMPEG_OPTIONS'] + '\n', 1))


def slim_media(kodi):
    step('media: removing Kodi QR codes and teletext font')
    for rel in ('media/qr', 'media/Fonts/teletext.ttf'):
        path = os.path.join(kodi, rel)
        if not os.path.exists(path):
            die('media: {} not found'.format(rel))
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)


def remove_addons(kodi):
    step('addons: removing unused system add-ons')
    remove = list_file('addons-remove.txt')
    addons_txt = os.path.join(kodi, 'cmake/installdata/common/addons.txt')
    manifest = os.path.join(kodi, 'system/addon-manifest.xml')
    lines = read(addons_txt).splitlines(True)
    mtext = read(manifest)
    for addon in remove:
        before = len(lines)
        lines = [l for l in lines if not l.startswith('addons/{}/'.format(addon))]
        path = os.path.join(kodi, 'addons', addon)
        if len(lines) == before and not os.path.isdir(path):
            die('{} is neither in addons.txt nor in addons/'.format(addon))
        mtext = re.sub(r'^\s*<addon( optional="true")?>{}</addon>\n'.format(re.escape(addon)), '', mtext, flags=re.M)
        shutil.rmtree(path, ignore_errors=True)
    write(addons_txt, ''.join(lines))
    write(manifest, mtext)


def slim_estuary(kodi):
    # Estuary only provides Kodi's dialogs (keyboard, select, video player
    # surface) and fonts for PM4K. Drop wallpapers, colour themes, screenshots
    # and all translations but English and Danish.
    step('skin: trimming Estuary to what PM4K uses')
    skin = os.path.join(kodi, 'addons/skin.estuary')
    for rel in ('extras', 'themes'):
        if not os.path.isdir(os.path.join(skin, rel)):
            die('Estuary: {} not found'.format(rel))
        shutil.rmtree(os.path.join(skin, rel))
    for f in glob.glob(os.path.join(skin, 'resources', 'screenshot-*.jpg')) + [os.path.join(skin, 'resources', 'fanart.jpg')]:
        os.remove(f)
    keep = {'resource.language.en_gb', 'resource.language.da_dk'}
    for d in os.listdir(os.path.join(skin, 'language')):
        if d not in keep:
            shutil.rmtree(os.path.join(skin, 'language', d))
    text = read(os.path.join(skin, 'addon.xml'))
    text = re.sub(r'\s*<screenshot>[^<]*</screenshot>', '', text)
    text = re.sub(r'\s*<fanart>[^<]*</fanart>', '', text)
    write(os.path.join(skin, 'addon.xml'), text)


def slim_python(kodi):
    # The APK ships the whole Python standard library. Drop the parts no add-on
    # here uses (dev tools, GUI toolkits, packaging tools).
    step('python: pruning unused standard library modules')
    mk = os.path.join(kodi, 'tools/android/packaging/Makefile.in')
    text = read(mk)
    old = 'rm -rf test config config-@PYTHON_VERSION@ lib-dynload ;'
    if old not in text:
        die('packaging Makefile.in: python prune anchor not found')
    prune = ' '.join(list_file('python-prune.txt'))
    write(mk, text.replace(old, 'rm -rf test config config-@PYTHON_VERSION@ lib-dynload ' + prune + ' ;'))


def precompile_python(kodi):
    # First start after an install/update compiled every imported module on the
    # box. Precompile with the depends' native Python (same version as the APK's).
    step('python: precompile standard library and add-ons (scripts/precompile.py)')
    mk = os.path.join(kodi, 'tools/android/packaging/Makefile.in')
    text = read(mk)
    anchor = 'find . -name "*.so" -exec rm -f {} \\;\n'
    if text.count(anchor) != 1:
        die('packaging Makefile.in: python rule anchor not found')
    script = os.path.join(ROOT, 'scripts', 'precompile.py')
    rule = ('\tNATIVEPREFIX=$(NATIVEPREFIX) python3 {} @PYTHON_VERSION@ '
            'xbmc/assets/python@PYTHON_VERSION@/lib/python@PYTHON_VERSION@ xbmc/assets/addons\n').format(script)
    write(mk, text.replace(anchor, anchor + rule, 1))


def lazy_chardet(addons):
    # requests imports chardet, and chardet imports all its language models
    # (megabytes of tables) up front: about a second on a TV box, at every start,
    # in every Python script. PM4K never needs to guess a text encoding at
    # start-up, so chardet loads its detector the first time it is used.
    init = None
    for root, _, files in os.walk(os.path.join(addons, 'script.module.chardet')):
        if '__init__.py' in files and os.path.basename(root) == 'chardet':
            init = os.path.join(root, '__init__.py')
    if not init:
        die('script.module.chardet: chardet/__init__.py not found')
    text = read(init)
    eager = ('from .charsetgroupprober import CharSetGroupProber\n'
             'from .charsetprober import CharSetProber\n'
             'from .enums import InputState\n'
             'from .resultdict import ResultDict\n'
             'from .universaldetector import UniversalDetector\n')
    if text.count(eager) != 1:
        die('chardet/__init__.py layout changed')
    text = text.replace(eager, (
        'from typing import TYPE_CHECKING\n'
        'if TYPE_CHECKING:  # PM4K TV: the detector is loaded on first use\n'
        '    from .resultdict import ResultDict\n\n\n'
        'def __getattr__(name):\n'
        '    if name in ("CharSetGroupProber", "CharSetProber", "InputState", "ResultDict", "UniversalDetector"):\n'
        '        import importlib\n'
        '        mod = {"CharSetGroupProber": ".charsetgroupprober", "CharSetProber": ".charsetprober",\n'
        '               "InputState": ".enums", "ResultDict": ".resultdict",\n'
        '               "UniversalDetector": ".universaldetector"}[name]\n'
        '        return getattr(importlib.import_module(mod, __name__), name)\n'
        '    raise AttributeError(name)\n'))
    text = text.replace(') -> ResultDict:', ') -> "ResultDict":').replace(') -> List[ResultDict]:', ') -> "List[ResultDict]":')
    text = text.replace('    detector = UniversalDetector(',
                        '    from .universaldetector import UniversalDetector\n'
                        '    from .charsetgroupprober import CharSetGroupProber\n'
                        '    from .charsetprober import CharSetProber\n'
                        '    from .enums import InputState\n'
                        '    detector = UniversalDetector(')
    write(init, text)


def bundle_addons(kodi, pm4k, modules):
    step('addons: bundling PM4K, its Python modules and service.pm4ktv')
    bundled = []

    dst = os.path.join(kodi, 'addons', 'script.plexmod')
    shutil.copytree(pm4k, dst, ignore=shutil.ignore_patterns('.git', '.github', '*.pyc', '__pycache__'))
    # Size: PM4K's own tests, and translations Kodi never loads (the app is English only).
    shutil.rmtree(os.path.join(dst, 'tests'), ignore_errors=True)
    lang = os.path.join(dst, 'resources', 'language')
    for d in os.listdir(lang):
        if d != 'resource.language.en_gb':
            shutil.rmtree(os.path.join(lang, d))
    bundled.append('script.plexmod')
    step('addons: PM4K TV changes to PM4K (scripts/pm4k_patches.py)')
    try:
        pm4k_patches.apply(dst)
    except pm4k_patches.PatchError as e:
        die('PM4K patch: {}'.format(e))
    step('addons: PM4K TV theme (scripts/theme.py)')
    try:
        theme.apply(kodi, dst)
    except RuntimeError as e:
        die(str(e))

    for mod in PYTHON_MODULES:
        src = os.path.join(modules, mod)
        if not os.path.isfile(os.path.join(src, 'addon.xml')):
            die('python module missing: ' + mod)
        shutil.copytree(src, os.path.join(kodi, 'addons', mod), ignore=shutil.ignore_patterns('*.pyc', '__pycache__'))
        bundled.append(mod)

    lazy_chardet(os.path.join(kodi, 'addons'))
    shutil.copytree(os.path.join(ROOT, 'addons', 'service.pm4ktv'), os.path.join(kodi, 'addons', 'service.pm4ktv'))
    bundled.append('service.pm4ktv')

    # Check PM4K's declared imports are all satisfied by something we ship.
    root = ET.parse(os.path.join(dst, 'addon.xml')).getroot()
    have = set(bundled) | set(os.listdir(os.path.join(kodi, 'addons')))
    for imp in root.iter('import'):
        if imp.get('addon') not in have:
            die('PM4K needs {} which is not bundled'.format(imp.get('addon')))

    addons_txt = os.path.join(kodi, 'cmake/installdata/common/addons.txt')
    text = read(addons_txt)
    text += ''.join('addons/{}/*\n'.format(a) for a in bundled)
    write(addons_txt, text)

    # Listed as optional system add-ons: enabled out of the box (Kodi disables
    # unknown add-ons it finds on disk), but the user may still disable them.
    manifest = os.path.join(kodi, 'system/addon-manifest.xml')
    mtext = read(manifest)
    entries = ''.join('  <addon optional="true">{}</addon>\n'.format(a) for a in bundled)
    if '</addons>' not in mtext:
        die('addon-manifest.xml: closing tag not found')
    mtext = mtext.replace('</addons>', entries + '</addons>')
    write(manifest, mtext)


def kiosk_startup(kodi):
    step('kiosk: replace Kodi Home with the PM4K TV loading screen')
    path = os.path.join(kodi, 'addons/skin.estuary/xml/Home.xml')
    if '<defaultcontrol>9000</defaultcontrol>' not in read(path):
        die('Estuary Home.xml changed upstream')
    write(path, kiosk_ui.home_xml())


def android_splash(kodi):
    step('android: splash screen colours and texts')
    res = os.path.join(kodi, 'tools/android/packaging/xbmc/res')
    write(os.path.join(res, 'drawable/progresscolor.xml'), kiosk_ui.SPLASH_PROGRESS_XML)
    for path, edits in [(os.path.join(res, 'layout/activity_splash.xml'), kiosk_ui.SPLASH_LAYOUT_EDITS),
                        (os.path.join(kodi, 'tools/android/packaging/xbmc/src/Splash.java.in'), kiosk_ui.SPLASH_TEXT_EDITS)]:
        text = read(path)
        for old, new in edits:
            if old not in text:
                die('{}: anchor not found: {}'.format(os.path.basename(path), old.strip()[:60]))
            text = text.replace(old, new)
        write(path, text)


def merge_settings(kodi):
    step('settings: merging PM4K-TV defaults into android.xml')
    settings = ET.parse(os.path.join(kodi, 'system/settings/settings.xml')).getroot()
    location = {}
    for section in settings.findall('section'):
        for category in section.findall('category'):
            for group in category.findall('group'):
                for setting in group.findall('setting'):
                    location[setting.get('id')] = (section.get('id'), category.get('id'), group.get('id'))

    android_path = os.path.join(kodi, 'system/settings/android.xml')
    tree = ET.parse(android_path)
    root = tree.getroot()

    def child(parent, tag, id_):
        for el in parent.findall(tag):
            if el.get('id') == id_:
                return el
        return ET.SubElement(parent, tag, {'id': id_})

    defaults = ET.parse(os.path.join(CONFIG, 'settings-defaults.xml')).getroot()
    for entry in defaults.findall('setting'):
        sid, value = entry.get('id'), (entry.text or '')
        if sid not in location:
            die('setting not found in settings.xml: ' + sid)
        sec, cat, grp = location[sid]
        setting = child(child(child(child(root, 'section', sec), 'category', cat), 'group', grp), 'setting', sid)
        default = setting.find('default')
        if default is None:
            default = ET.SubElement(setting, 'default')
        default.text = value
        print('    {} = {!r}'.format(sid, value))

    ET.indent(tree, space='  ')
    tree.write(android_path, encoding='utf-8', xml_declaration=True)


def version_code(version):
    m = re.match(r'^(\d+)\.(\d+)\.(\d+)', version)
    if not m:
        die('bad version: ' + version)
    major, minor, patch = (int(x) for x in m.groups())
    if minor > 999 or patch > 999:
        die('version parts must be < 1000: ' + version)
    return major * 1000000 + minor * 1000 + patch


def android_integration(kodi, version):
    step('android: version {} (code {})'.format(version, version_code(version)))
    code = version_code(version)
    if code < 1:
        code = 1
    install = os.path.join(kodi, 'cmake/scripts/android/Install.cmake')
    text = read(install)
    anchor = 'math(EXPR APP_VERSION_CODE_ANDROID "(${major} * 100 + ${minor}) * 1000 + ${patch}")\n'
    if anchor not in text:
        die('Install.cmake: versionCode anchor not found')
    text = text.replace(anchor, anchor + 'set(APP_VERSION_CODE_ANDROID {})  # PM4K-TV\n'.format(code))

    step('android: update installer provider')
    anchor = '                  src/content/XBMCYTDLContentProvider.java\n'
    if anchor not in text:
        die('Install.cmake: package_files anchor not found')
    text = text.replace(anchor, anchor + '                  src/content/PM4KUpdateProvider.java\n')
    write(install, text)
    shutil.copyfile(os.path.join(ROOT, 'android', 'PM4KUpdateProvider.java.in'),
                    os.path.join(kodi, 'tools/android/packaging/xbmc/src/content/PM4KUpdateProvider.java.in'))

    manifest = os.path.join(kodi, 'tools/android/packaging/xbmc/AndroidManifest.xml.in')
    text = read(manifest)
    for old, new in [
        ('android:versionName="@APP_VERSION@"', 'android:versionName="{}"'.format(version)),
        ('    <uses-permission android:name="android.permission.INTERNET" />\n',
         '    <uses-permission android:name="android.permission.INTERNET" />\n'
         '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />\n'),
        ('        <provider\n            android:name=".content.XBMCMediaContentProvider"',
         '        <provider\n'
         '            android:name=".content.PM4KUpdateProvider"\n'
         '            android:authorities="@APP_PACKAGE@.update"\n'
         '            android:exported="false"\n'
         '            android:grantUriPermissions="true" />\n\n'
         '        <provider\n            android:name=".content.XBMCMediaContentProvider"'),
    ]:
        if old not in text:
            die('AndroidManifest.xml.in: anchor not found: ' + old.strip()[:60])
        text = text.replace(old, new, 1)
    write(manifest, text)

    gradle = os.path.join(kodi, 'tools/android/packaging/xbmc/build.gradle.in')
    text = read(gradle)
    if 'versionName "@APP_VERSION@"' not in text:
        die('build.gradle.in: versionName anchor not found')
    write(gradle, text.replace('versionName "@APP_VERSION@"', 'versionName "{}"'.format(version)))

    step('android: allow StartAndroidActivity without a target package')
    app = os.path.join(kodi, 'xbmc/platform/android/activity/XBMCApp.cpp')
    text = read(app)
    old = '  newIntent.setPackage(package);\n'
    if text.count(old) != 1:
        die('XBMCApp.cpp: setPackage anchor not found')
    write(app, text.replace(old, '  if (!package.empty())  // PM4K-TV: lets the updater open the system installer\n  '
                                 + old.lstrip(' ')))

    step('android: no AirTunes library in the APK')
    mk = os.path.join(kodi, 'tools/android/packaging/Makefile.in')
    text = read(mk)
    for old, new in [
        ('OBJS = libshairplay.so\n', 'OBJS =\n'),
        ('\tcp -fpL $(SRCLIBS) xbmc/obj/local/$(CPU)/\n',
         '\t$(if $(strip $(SRCLIBS)),cp -fpL $(SRCLIBS) xbmc/obj/local/$(CPU)/,true)\n'),
    ]:
        if old not in text:
            die('packaging Makefile.in: anchor not found: ' + old.strip())
        text = text.replace(old, new, 1)
    write(mk, text)

    step('service.pm4ktv: build info')
    info = {
        'version': version,
        'version_code': code,
        'package': BRANDING['APP_PACKAGE'],
        'repo': '8BiTw0LF/PM4K-TV',
        # TMDb key for the weighted-rating sort (repo secret PM4KTV_TMDB_KEY)
        'tmdb_key': os.environ.get('PM4KTV_TMDB_KEY', '').strip(),
        # Upload log -> private GitHub repo (secret PM4KTV_LOG_TOKEN: fine-grained
        # token, Contents read/write on that one repo only)
        'log_repo': '8BiTw0LF/PM4K-TV-logs',
        'log_token': os.environ.get('PM4KTV_LOG_TOKEN', '').strip(),
    }
    step('service.pm4ktv: TMDb key ' + ('present' if info['tmdb_key'] else 'MISSING (no weighted sort)'))
    step('service.pm4ktv: log token ' + ('present' if info['log_token'] else 'MISSING (Upload log uses paste.kodi.tv)'))
    res = os.path.join(kodi, 'addons', 'service.pm4ktv', 'resources')
    os.makedirs(res, exist_ok=True)
    write(os.path.join(res, 'build.json'), json.dumps(info, indent=2) + '\n')


def cmake_options():
    return ' '.join(list_file('cmake-options.txt'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kodi', required=True)
    ap.add_argument('--pm4k', required=True)
    ap.add_argument('--modules', required=True)
    ap.add_argument('--version', default=os.environ.get('PM4KTV_VERSION', '0.0.0-dev'))
    args = ap.parse_args()

    kodi = os.path.abspath(args.kodi)
    if os.path.exists(os.path.join(kodi, '.pm4ktv-prepared')):
        die('Kodi tree already prepared; start from a clean checkout')

    brand(kodi)
    slim_depends(kodi)
    depends_flags(kodi)
    slim_media(kodi)
    remove_addons(kodi)
    slim_estuary(kodi)
    slim_python(kodi)
    precompile_python(kodi)
    bundle_addons(kodi, os.path.abspath(args.pm4k), os.path.abspath(args.modules))
    merge_settings(kodi)
    kiosk_startup(kodi)
    android_splash(kodi)
    android_integration(kodi, args.version)

    for patch in sorted(glob.glob(os.path.join(ROOT, 'patches', '*.patch'))):
        step('patch: ' + os.path.basename(patch))
        subprocess.run(['git', '-C', kodi, 'apply', '--whitespace=nowarn', patch], check=True)

    write(os.path.join(kodi, '.pm4ktv-prepared'), 'ok\n')
    step('done')


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--cmake-options':
        print(cmake_options())
    else:
        main()

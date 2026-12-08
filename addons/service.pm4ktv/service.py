# -*- coding: utf-8 -*-
"""
PM4K-TV background service.

1. First run: turns on PM4K's own auto-start setting once and starts PM4K.
2. App updates: checks this project's GitHub releases (at start, then once a day),
   and when a newer PM4K-TV release exists, downloads only the APK for this
   device's architecture and opens Android's installer.

PM4K itself is not updated here: PM4K's built-in updater handles it, so a new
APK is only published when the app itself (Kodi core, player, settings) changes.
"""
import hashlib
import json
import os
import re
import struct
import sys

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo('path'))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
FIRST_RUN_MARKER = os.path.join(PROFILE, 'first_run_done')

CHECK_INTERVAL = 24 * 3600
START_DELAY = 90
APK_MIME = 'application/vnd.android.package-archive'
FLAG_GRANT_READ_URI_PERMISSION = 0x00000001
FLAG_ACTIVITY_NEW_TASK = 0x10000000


def log(msg, level=xbmc.LOGINFO):
    xbmc.log('[{}] {}'.format(ADDON_ID, msg), level)


def L(string_id):
    return ADDON.getLocalizedString(string_id)


def load_build_info():
    try:
        with open(os.path.join(ADDON_PATH, 'resources', 'build.json')) as f:
            return json.load(f)
    except (IOError, OSError, ValueError):
        return {}


BUILD = load_build_info()


# ----------------------------------------------------------------- first run

def pm4k_busy():
    for prop in ('running', 'started', 'waiting_for_start'):
        if xbmc.getInfoLabel('Window(10000).Property(script.plex.{})'.format(prop)):
            return True
    return False


def first_run(monitor):
    if os.path.exists(FIRST_RUN_MARKER):
        return
    try:
        pm4k = xbmcaddon.Addon('script.plexmod')
    except RuntimeError:
        log('script.plexmod not available')
        return

    pm4k.setSetting('kiosk.mode', 'true')
    pm4k.setSetting('kiosk.always', 'true')
    os.makedirs(PROFILE, exist_ok=True)
    with open(FIRST_RUN_MARKER, 'w') as f:
        f.write('1')
    log('first run: enabled PM4K auto-start')

    # PM4K's own service may have read kiosk.mode before we set it.
    if monitor.waitForAbort(3):
        return
    if not pm4k_busy():
        xbmc.executebuiltin('RunScript(script.plexmod,2)')


# ------------------------------------------------------------------- updates

def version_code(version):
    m = re.match(r'^v?(\d+)\.(\d+)\.(\d+)', version or '')
    if not m:
        return 0
    major, minor, patch = (int(x) for x in m.groups())
    return major * 1000000 + minor * 1000 + patch


def device_abi():
    # The ABI of this process, not the CPU: a 32-bit build on a 64-bit chip must
    # keep getting the 32-bit APK.
    return 'arm64-v8a' if struct.calcsize('P') == 8 else 'armeabi-v7a'


def android_sdk():
    # Kodi reports e.g. "Android 9.0 API level 28". Unknown -> assume modern.
    m = re.search(r'API level (\d+)', xbmc.getInfoLabel('System.OSVersionInfo'))
    return int(m.group(1)) if m else 99


def http_get_json(url):
    import requests
    r = requests.get(url, timeout=20, headers={'Accept': 'application/vnd.github+json',
                                               'User-Agent': 'PM4K-TV/{}'.format(BUILD.get('version', '?'))})
    r.raise_for_status()
    return r.json()


def find_update():
    repo = BUILD.get('repo')
    if not repo:
        return None
    release = http_get_json('https://api.github.com/repos/{}/releases/latest'.format(repo))
    tag = release.get('tag_name', '')
    if version_code(tag) <= int(BUILD.get('version_code', 0)):
        return None
    suffix = '-{}.apk'.format(device_abi())
    for asset in release.get('assets', []):
        if asset.get('name', '').endswith(suffix):
            return {
                'version': tag.lstrip('v'),
                'notes': (release.get('body') or '').strip(),
                'name': asset['name'],
                'url': asset['browser_download_url'],
                'size': asset.get('size', 0),
                'digest': asset.get('digest') or '',
            }
    log('release {} has no APK for {}'.format(tag, device_abi()), xbmc.LOGWARNING)
    return None


def update_dir():
    # Kodi's HOME on Android is the app's external files dir; on Android < 7 the
    # installer reads the APK from there through a file:// URI.
    base = os.environ.get('HOME') or PROFILE
    path = os.path.join(base, 'pm4ktv-update')
    os.makedirs(path, exist_ok=True)
    return path


def download(update):
    import requests
    dest_dir = update_dir()
    for old in os.listdir(dest_dir):
        try:
            os.remove(os.path.join(dest_dir, old))
        except OSError:
            pass
    dest = os.path.join(dest_dir, update['name'])
    progress = xbmcgui.DialogProgress()
    progress.create('PM4K TV', L(32010).format(update['version']))
    sha = hashlib.sha256()
    done = 0
    try:
        with requests.get(update['url'], stream=True, timeout=30) as r:
            r.raise_for_status()
            total = int(r.headers.get('content-length') or update['size'] or 0)
            with open(dest, 'wb') as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if progress.iscanceled():
                        raise KeyboardInterrupt
                    f.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    if total:
                        progress.update(int(done * 100 / total))
    finally:
        progress.close()

    if update['size'] and done != update['size']:
        raise IOError('size mismatch')
    if update['digest'].startswith('sha256:') and update['digest'][7:] != sha.hexdigest():
        raise IOError('checksum mismatch')
    return dest


def launch_installer(path):
    if android_sdk() >= 24:
        uri = 'content://{}.update{}'.format(BUILD['package'], path)
        flags = FLAG_ACTIVITY_NEW_TASK | FLAG_GRANT_READ_URI_PERMISSION
    else:
        uri = 'file://' + path
        flags = FLAG_ACTIVITY_NEW_TASK
    log('opening installer for {}'.format(uri))
    xbmc.executebuiltin('StartAndroidActivity("",android.intent.action.VIEW,{},"{}",{})'.format(
        APK_MIME, uri, flags))


def check_for_update(monitor, manual=False):
    if ADDON.getSetting('update_check') == 'false' and not manual:
        return
    try:
        update = find_update()
    except Exception as e:
        log('update check failed: {}'.format(e), xbmc.LOGWARNING)
        return
    if not update:
        log('up to date ({})'.format(BUILD.get('version')))
        return
    if not manual and ADDON.getSetting('skipped_version') == update['version']:
        return

    # Never interrupt playback.
    while xbmc.Player().isPlaying():
        if monitor.waitForAbort(30):
            return

    notes = update['notes'].splitlines()[:8]
    text = L(32011).format(update['version'], BUILD.get('version', '?'))
    if notes:
        text += '\n\n' + '\n'.join(notes)
    if not xbmcgui.Dialog().yesno('PM4K TV', text, nolabel=L(32012), yeslabel=L(32013)):
        ADDON.setSetting('skipped_version', update['version'])
        return

    try:
        path = download(update)
    except KeyboardInterrupt:
        return
    except Exception as e:
        log('download failed: {}'.format(e), xbmc.LOGERROR)
        xbmcgui.Dialog().ok('PM4K TV', L(32014))
        return
    launch_installer(path)


def main():
    monitor = xbmc.Monitor()
    first_run(monitor)

    if not BUILD.get('package') or xbmc.getCondVisibility('!System.Platform.Android'):
        return
    if monitor.waitForAbort(START_DELAY):
        return
    while True:
        check_for_update(monitor)
        if monitor.waitForAbort(CHECK_INTERVAL):
            return


def manual_check():
    if not BUILD.get('package'):
        xbmcgui.Dialog().ok('PM4K TV', L(32016))
        return
    before = ADDON.getSetting('skipped_version')
    ADDON.setSetting('skipped_version', '')
    try:
        update = find_update()
    except Exception as e:
        log('update check failed: {}'.format(e), xbmc.LOGWARNING)
        xbmcgui.Dialog().ok('PM4K TV', L(32014))
        ADDON.setSetting('skipped_version', before)
        return
    if not update:
        xbmcgui.Dialog().ok('PM4K TV', L(32015).format(BUILD.get('version', '?')))
        return
    check_for_update(xbmc.Monitor(), manual=True)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'check':
        manual_check()
    else:
        main()

# -*- coding: utf-8 -*-
"""
PM4K-TV background service.

1. Kiosk guard: PM4K is the whole app. If PM4K exits, the app closes instead of
   falling back to Kodi's menus.
2. App updates: checks this project's GitHub releases (at start, then once a day),
   and when a newer PM4K-TV release exists, downloads only the APK for this
   device's architecture and opens Android's installer.

PM4K's own updater is switched off (PM4K TV patches PM4K); new PM4K versions
come as PM4K TV releases through this updater.
"""
import hashlib
import json
import os
import re
import struct
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo('path'))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))

CHECK_INTERVAL = 24 * 3600
START_DELAY = 8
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


# --------------------------------------------------------------------- kiosk
# The skin's Startup window launches PM4K (see prepare.py). This guard makes sure
# the user never ends up in Kodi's own menus: if PM4K is not running, the app
# quits instead of showing Kodi Home.

KIOSK_GRACE = 3          # seconds PM4K may be gone (it restarts itself after a self-update)
KIOSK_START_TIMEOUT = 45
EXIT_TIMEOUT = 6         # seconds PM4K may take to shut down after Exit # seconds to wait for PM4K's first start


def pm4k_active():
    for prop in ('running', 'started', 'waiting_for_start', 'rendering'):
        if xbmc.getInfoLabel('Window(10000).Property(script.plex.{})'.format(prop)):
            return True
    return False


class KioskGuard(object):
    def __init__(self):
        self.seen_running = False
        self.gone_since = None
        self.started_at = time.time()
        self.relaunched = False
        self.exiting_since = None

    def tick(self):
        # The user chose Exit in PM4K: PM4K already sent the app to the Android
        # home screen; give it a moment to shut down cleanly, then quit.
        if xbmc.getInfoLabel('Window(Home).Property(pm4ktv.exiting)'):
            if self.exiting_since is None:
                self.exiting_since = time.time()
            elif time.time() - self.exiting_since > EXIT_TIMEOUT and self.gone_since != float('inf'):
                log('PM4K still shutting down after exit, quitting the app')
                self.gone_since = float('inf')
                xbmc.executebuiltin('Quit')
                return
        if pm4k_active():
            self.seen_running = True
            self.gone_since = None
            return
        if xbmc.Player().isPlaying():
            return
        now = time.time()
        if not self.seen_running:
            # PM4K never came up (startup window failed?) - try once ourselves.
            if not self.relaunched and now - self.started_at > 8:
                log('PM4K not started yet, launching it')
                self.relaunched = True
                xbmc.executebuiltin('RunScript(script.plexmod,2)')
            elif now - self.started_at > KIOSK_START_TIMEOUT:
                log('PM4K failed to start, quitting', xbmc.LOGERROR)
                xbmc.executebuiltin('Quit')
                self.started_at = float('inf')
            return
        if self.gone_since is None:
            self.gone_since = now
        elif now - self.gone_since > KIOSK_GRACE:
            log('PM4K exited, closing the app instead of showing Kodi')
            self.gone_since = float('inf')
            xbmc.executebuiltin('Minimize')  # straight back to the Android home screen
            xbmc.executebuiltin('Quit')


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


GUARD = [None]
BUSY_WINDOWS = ('progressdialog', 'extendedprogressdialog', 'busydialog', 'busydialognocancel',
                'yesnodialog', 'okdialog', 'selectdialog', 'notification')


def wait_until_idle(monitor, timeout=90):
    """PM4K shows its own dialogs while starting (sign-in, 'Rendering templates'
    after an update). Kodi has a single instance of each dialog, so ours must
    not open until those are gone, or they close or hijack ours."""
    quiet, end = 0, time.time() + timeout
    while time.time() < end:
        busy = xbmc.Player().isPlaying() or any(
            xbmc.getCondVisibility('Window.IsActive({})'.format(w)) for w in BUSY_WINDOWS)
        quiet = 0 if busy else quiet + 1
        if quiet >= 3:
            return True
        if monitor.waitForAbort(1):
            return False
        if GUARD[0] is not None:
            GUARD[0].tick()  # keep the exit handling alive while we wait
    return False


def _download_once(update, dest, progress):
    import requests
    sha = hashlib.sha256()
    done = 0
    with requests.get(update['url'], stream=True, timeout=30,
                      headers={'User-Agent': 'PM4K-TV/{}'.format(BUILD.get('version', '?'))}) as r:
        r.raise_for_status()
        total = int(r.headers.get('content-length') or update['size'] or 0)
        with open(dest, 'wb') as f:
            for chunk in r.iter_content(chunk_size=256 * 1024):
                f.write(chunk)
                sha.update(chunk)
                done += len(chunk)
                if total:
                    progress.update(int(done * 100 / total), 'PM4K TV',
                                    L(32010).format(update['version']))
    if update['size'] and done != update['size']:
        raise IOError('size mismatch ({} of {} bytes)'.format(done, update['size']))
    if update['digest'].startswith('sha256:') and update['digest'][7:] != sha.hexdigest():
        raise IOError('checksum mismatch')


def download(update, monitor):
    dest_dir = update_dir()
    for old in os.listdir(dest_dir):
        try:
            os.remove(os.path.join(dest_dir, old))
        except OSError:
            pass
    dest = os.path.join(dest_dir, update['name'])
    # Background progress (corner of the screen): it never collides with the
    # modal progress dialogs PM4K uses itself.
    progress = xbmcgui.DialogProgressBG()
    progress.create('PM4K TV', L(32010).format(update['version']))
    try:
        for attempt in range(1, 4):
            try:
                _download_once(update, dest, progress)
                return dest
            except Exception as e:
                log('download attempt {} failed: {}'.format(attempt, e), xbmc.LOGWARNING)
                if attempt == 3 or monitor.waitForAbort(3 * attempt):
                    raise
    finally:
        progress.close()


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

    # Never interrupt playback or PM4K's own start-up dialogs.
    for _ in range(5):
        if not wait_until_idle(monitor, timeout=300):
            if monitor.abortRequested():
                return
            continue
        notes = update['notes'].splitlines()[:8]
        text = L(32011).format(update['version'], BUILD.get('version', '?'))
        if notes:
            text += '\n\n' + '\n'.join(notes)
        opened = time.time()
        answer = xbmcgui.Dialog().yesnocustom('PM4K TV', text, '', nolabel=L(32012), yeslabel=L(32013))
        if answer == 1:
            break
        if answer == 0:
            ADDON.setSetting('skipped_version', update['version'])
            return
        # Closed without an answer. Within a moment of opening, PM4K closed it
        # (start-up); ask again once things are quiet. Otherwise the user
        # pressed Back: ask again at the next start.
        if time.time() - opened > 2:
            return
        log('update dialog was closed by another window; asking again')
    else:
        return

    try:
        path = download(update, monitor)
    except Exception as e:
        log('download failed: {}'.format(e), xbmc.LOGERROR)
        xbmcgui.Dialog().ok('PM4K TV', L(32014) + '\n\n[COLOR FFB0A4C6]{}[/COLOR]'.format(e))
        return
    if not wait_until_idle(monitor, timeout=60):
        log('installer opened while busy')
    launch_installer(path)


def main():
    monitor = xbmc.Monitor()
    # Kodi's detailed log has no switch in the app; make sure it is off (the
    # start-up measurement of the 0.1 test versions could leave it on).
    xbmc.executeJSONRPC('{"jsonrpc":"2.0","id":1,"method":"Settings.SetSettingValue",'
                        '"params":{"setting":"debug.showloginfo","value":false}}')
    guard = KioskGuard()
    GUARD[0] = guard
    updates = bool(BUILD.get('package')) and xbmc.getCondVisibility('System.Platform.Android')
    next_check = time.time() + START_DELAY

    while not monitor.waitForAbort(1):
        guard.tick()
        if updates and time.time() >= next_check and not xbmc.Player().isPlaying():
            next_check = time.time() + CHECK_INTERVAL
            check_for_update(monitor)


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

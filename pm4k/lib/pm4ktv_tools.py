# -*- coding: utf-8 -*-
"""
PM4K TV troubleshooting tools.

- mark(name): "[PM4K TV timing]" lines in the log with the seconds since PM4K
  was started, at the steps of start-up (always on, a handful of lines).
- profiling: with the "Measure start-up speed" setting on, the next start is
  run under cProfile until the Home screen has its content; the 40 slowest
  functions are written to the log, then the setting switches itself off.
- upload_log(): uploads the log (tokens, passwords and e-mail addresses
  removed) to paste.kodi.tv, the service Kodi's own log uploader uses, and
  shows the short code to pass on.
"""
from __future__ import absolute_import

import io
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

T0 = time.time()
_profile = [None]
_marks = set()


def mark(name, once=True):
    if once and name in _marks:
        return
    _marks.add(name)
    xbmc.log('[PM4K TV timing] {:6.2f}s  {}'.format(time.time() - T0, name), xbmc.LOGINFO)
    if name == 'home ready':
        stop_profile()


# -- profiling -----------------------------------------------------------------

def _setting(key, default=False):
    try:
        from lib import util
        return util.getSetting(key, default)
    except Exception:
        return default


def start_profile():
    if not _setting('pm4ktv_profile', False):
        return
    try:
        import cProfile
        _profile[0] = cProfile.Profile()
        _profile[0].enable()
        xbmc.log('[PM4K TV profile] started', xbmc.LOGINFO)
    except Exception as e:
        xbmc.log('[PM4K TV profile] could not start: {}'.format(e), xbmc.LOGWARNING)


def stop_profile():
    pr = _profile[0]
    if pr is None:
        return
    _profile[0] = None
    try:
        import pstats
        pr.disable()
        out = io.StringIO()
        stats = pstats.Stats(pr, stream=out)
        stats.sort_stats('cumulative').print_stats(40)
        stats.sort_stats('tottime').print_stats(25)
        for line in out.getvalue().splitlines():
            if line.strip():
                xbmc.log('[PM4K TV profile] ' + line, xbmc.LOGINFO)
    except Exception as e:
        xbmc.log('[PM4K TV profile] failed: {}'.format(e), xbmc.LOGWARNING)
    try:
        from lib import util
        util.setSetting('pm4ktv_profile', False)
    except Exception:
        pass


# -- log upload ----------------------------------------------------------------

_SECRETS = [
    (re.compile(r'(X-Plex-Token[=:"\s]+)[A-Za-z0-9_\-~.]{6,}', re.I), r'\1<token>'),
    (re.compile(r'((?:auth|access)?[Tt]oken["\']?\s*[:=]\s*["\']?)[A-Za-z0-9_\-~.]{8,}'), r'\1<token>'),
    (re.compile(r'(api_key[=:"\s]+)[A-Za-z0-9]{16,}', re.I), r'\1<key>'),
    (re.compile(r'(password["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.I), r'\1<hidden>'),
    (re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'), '<e-mail>'),
]
MAX_BYTES = 900 * 1024


def _log_file():
    folder = xbmcvfs.translatePath('special://logpath')
    for name in ('pm4ktv.log', 'kodi.log'):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            return path
    logs = [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith('.log') and not f.endswith('.old.log')]
    return max(logs, key=os.path.getmtime) if logs else None


def upload_log():
    import requests
    path = _log_file()
    if not path:
        xbmcgui.Dialog().ok('PM4K TV', 'No log file found.')
        return
    with io.open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    for rx, repl in _SECRETS:
        text = rx.sub(repl, text)
    data = text.encode('utf-8')
    if len(data) > MAX_BYTES:  # keep the end: that is where the problem is
        data = data[-MAX_BYTES:]
        data = data[data.find(b'\n') + 1:]
    progress = xbmcgui.DialogProgressBG()
    progress.create('PM4K TV', 'Uploading log...')
    try:
        r = requests.post('https://paste.kodi.tv/documents', data=data, timeout=30,
                          headers={'Content-Type': 'text/plain; charset=utf-8'})
        r.raise_for_status()
        key = r.json()['key']
    except Exception as e:
        progress.close()
        xbmcgui.Dialog().ok('PM4K TV', 'Upload failed:\n{}'.format(e))
        return
    progress.close()
    xbmc.log('[PM4K TV] log uploaded: https://paste.kodi.tv/{}'.format(key), xbmc.LOGINFO)
    xbmcgui.Dialog().ok('PM4K TV', 'Log uploaded. Pass on this code:\n\n[B][COLOR FFFF8A1F]{}[/COLOR][/B]\n\n'
                                   '(paste.kodi.tv/{})'.format(key, key))


mark('PM4K started')

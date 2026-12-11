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
    if name == 'PM4K modules loaded':
        imports_done()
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
        xbmc.executeJSONRPC('{"jsonrpc":"2.0","id":1,"method":"Settings.SetSettingValue",'
                            '"params":{"setting":"debug.showloginfo","value":false}}')
    except Exception:
        pass


# -- log upload ----------------------------------------------------------------

_SECRETS = [
    (re.compile(r'(X-Plex-Token[=:"\s]+)[A-Za-z0-9_\-~.]{6,}', re.I), r'\1<token>'),
    (re.compile(r'((?:auth|access)?[Tt]oken["\']?\s*[:=]\s*["\']?)[A-Za-z0-9_\-~.]{8,}'), r'\1<token>'),
    (re.compile(r'(api_key[=:"\s]+)[A-Za-z0-9]{16,}', re.I), r'\1<key>'),
    (re.compile(r'(password["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+', re.I), r'\1<hidden>'),
    (re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'), '<e-mail>'),
    (re.compile(r'(github_pat_|ghp_|gho_)[A-Za-z0-9_]{10,}'), '<token>'),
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


# Kodi's start-up chatter that says nothing about PM4K (GL extensions, codec
# lists, add-on lists, keymaps): left out of uploads and reports.
_NOISE = re.compile(r'GL_EXTENSIONS|EGL_|Mediacodec decoder|CAddonMgr::FindAddons|Loading special://xbmc/system/keymaps|'
                    r'CKeyboardLayoutManager|GL_VENDOR|GL_RENDERER|GL_SHADING|RetroPlayer|SetNativeResolution')


def _read_log(only_last_start=True):
    path = _log_file()
    if not path:
        return None
    with io.open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    if only_last_start:  # from the last "Starting PM4KTV" on
        k = text.rfind('Starting PM4KTV')
        if k > 0:
            text = text[text.rfind('\n', 0, k) + 1:]
    for rx, repl in _SECRETS:
        text = rx.sub(repl, text)
    return '\n'.join(l for l in text.splitlines() if not _NOISE.search(l))


def _stamp(line):
    try:
        import datetime
        return datetime.datetime.strptime(line[:23], '%Y-%m-%d %H:%M:%S.%f').timestamp()
    except Exception:
        return None


def report_text():
    """The measurement in short: timing marks, slowest functions, errors."""
    text = _read_log() or ''
    out, prof = [], []
    start = None
    for line in text.splitlines():
        ts = _stamp(line)
        if start is None and 'Starting PM4KTV' in line:
            start = ts
            out.append('  0.00s  app started (Kodi)')
        elif start is not None and ts is not None and 'Running the application' in line:
            out.append('{:6.2f}s  Kodi ready'.format(ts - start))
        if '[PM4K TV timing]' in line:
            mark_text = line.split('[PM4K TV timing]', 1)[1].strip()
            if start is not None and ts is not None:
                mark_text = '{:6.2f}s  {}'.format(ts - start, mark_text.split('s', 1)[1].strip())
            out.append(mark_text)
        elif '[PM4K TV profile]' in line:
            prof.append(line.split('[PM4K TV profile]', 1)[1].rstrip())
        elif ' error <' in line or 'Traceback' in line:
            out.append('ERROR ' + line.split('>:', 1)[-1].strip()[:150])
    # Pauses: where nothing was logged for a while between app start and
    # 'home ready' (with Kodi's detailed log on, that shows Kodi's slow steps).
    gaps, prev, prev_line = [], None, ''
    for line in text.splitlines():
        ts = _stamp(line)
        if ts is None:
            continue
        if prev is not None and ts - prev > 0.25 and start is not None:
            gaps.append((ts - prev, prev - start, prev_line.split('>:', 1)[-1].strip()[:110],
                         line.split('>:', 1)[-1].strip()[:110]))
        prev, prev_line = ts, line
        if '[PM4K TV timing]' in line and 'home ready' in line:
            break
    if gaps:
        out += ['', 'Pauses (s, at s, last line before / first line after):']
        for g in sorted(gaps, reverse=True)[:10]:
            out += ['{:5.2f} @{:5.2f}  {}'.format(g[0], g[1], g[2]), '              -> {}'.format(g[3])]
    screens = [l.split('[PM4K TV screen]', 1)[1].strip() for l in text.splitlines() if '[PM4K TV screen]' in l]
    if screens:
        out += ['', 'Screens (s from opening to ready, newest last):'] + screens[-25:]
    head = [l for l in text.splitlines()[:40] if 'Running on' in l or 'Starting PM4KTV' in l]
    lines = [h.split('>:', 1)[-1].strip() for h in head] + [''] + out
    if prof:
        imports = [p.strip() for p in prof if p.strip().startswith('import ')]
        if imports:
            lines += ['', 'Slowest imports (own time):'] + imports[:16]
        lines += ['', 'Slowest functions (cumulative s):']
        for p in prof:
            parts = p.split()
            # pstats rows: ncalls tottime percall cumtime percall filename:lineno(function)
            if len(parts) >= 6 and parts[3].replace('.', '', 1).isdigit() and (':' in parts[5] or '{' in parts[5]):
                where = parts[5].split('/')[-1] if '/' in parts[5] else parts[5]
                lines.append('{:>8} {}'.format(parts[3], where[:90]))
    else:
        lines += ['', 'No profile in this log: turn on "Measure start-up speed" and restart the app.']
    return '\n'.join(lines)


def show_report():
    xbmcgui.Dialog().textviewer('PM4K TV: start-up measurement', report_text())


def _build_info():
    import json
    try:
        with open(xbmcvfs.translatePath('special://xbmc/addons/service.pm4ktv/resources/build.json')) as f:
            return json.load(f)
    except Exception:
        return {}


def _upload_github(info, data):
    """Put the log in the private log repo; returns its short code."""
    import base64
    import random
    import requests
    code = time.strftime('%Y%m%d-%H%M') + '-' + ''.join(random.choice('abcdefghjkmnpqrstuvwxyz23456789')
                                                        for _ in range(4))
    r = requests.put('https://api.github.com/repos/{}/contents/logs/{}.txt'.format(info['log_repo'], code),
                     json={'message': 'log ' + code + ' (PM4K TV ' + str(info.get('version', '?')) + ')',
                           'content': base64.b64encode(data).decode('ascii')},
                     headers={'Authorization': 'Bearer ' + info['log_token'],
                              'Accept': 'application/vnd.github+json'}, timeout=60)
    r.raise_for_status()
    return code


def _upload_paste(data):
    import requests
    r = requests.post('https://paste.kodi.tv/documents', data=data, timeout=30,
                      headers={'Content-Type': 'text/plain; charset=utf-8'})
    r.raise_for_status()
    return 'paste.kodi.tv/' + r.json()['key']


def upload_log():
    text = _read_log()
    if text is None:
        xbmcgui.Dialog().ok('PM4K TV', 'No log file found.')
        return
    data = text.encode('utf-8')
    if len(data) > MAX_BYTES:  # keep the end: that is where the problem is
        data = data[-MAX_BYTES:]
        data = data[data.find(b'\n') + 1:]
    info = _build_info()
    progress = xbmcgui.DialogProgressBG()
    progress.create('PM4K TV', 'Uploading log...')
    try:
        if info.get('log_token') and info.get('log_repo'):
            code = _upload_github(info, data)
        else:
            code = _upload_paste(data)
    except Exception as e:
        progress.close()
        xbmcgui.Dialog().ok('PM4K TV', 'Upload failed:\n{}'.format(e))
        return
    progress.close()
    xbmc.log('[PM4K TV] log uploaded: {}'.format(code), xbmc.LOGINFO)
    xbmcgui.Dialog().ok('PM4K TV', 'Log uploaded. Pass on this code:  [B][COLOR FFFF8A1F]{}[/COLOR][/B]'.format(code))


# -- import timing (only for a measured start) -------------------------------

_imports = []


def _profiling_requested():
    try:
        import xbmcaddon
        return xbmcaddon.Addon('script.plexmod').getSetting('pm4ktv_profile') == 'true'
    except Exception:
        return False


def _time_imports():
    """Time PM4K's imports like python -X importtime: the time each module
    takes on its own (its sub-imports subtracted)."""
    import builtins
    real = builtins.__import__
    stack = []
    own = {}

    def timed(name, globals=None, locals=None, fromlist=(), level=0):
        label = name
        if level and globals:
            pkg = globals.get('__package__') or ''
            label = '{}.{}'.format(pkg, name) if name else pkg
        if fromlist and not level and name in ('lib', 'lib.windows'):
            label = '{}.{}'.format(name, ','.join(fromlist))
        stack.append(0.0)
        t = time.time()
        try:
            return real(name, globals, locals, fromlist, level)
        finally:
            dt = time.time() - t
            children = stack.pop()
            if stack:
                stack[-1] += dt
            own[label] = own.get(label, 0.0) + dt - children

    builtins.__import__ = timed

    def restore():
        builtins.__import__ = real
        _imports.extend((dt, n) for n, dt in own.items())
        total = sum(own.values())
        xbmc.log('[PM4K TV profile] import {:6.3f}s TOTAL'.format(total), xbmc.LOGINFO)
        for dt, name in sorted(_imports, reverse=True)[:30]:
            xbmc.log('[PM4K TV profile] import {:6.3f}s {}'.format(dt, name), xbmc.LOGINFO)
    return restore


_restore_imports = _time_imports() if _profiling_requested() else None


def imports_done():
    global _restore_imports
    if _restore_imports:
        _restore_imports()
        _restore_imports = None


mark('PM4K started')

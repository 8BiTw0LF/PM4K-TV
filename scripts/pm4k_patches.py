"""
PM4K TV's changes to the bundled PM4K, applied by prepare.py.

In PM4K TV, PM4K is the whole app: it never starts "from Kodi", there are no
Kodi menus to go back to, no network shares and no Kodi subtitle add-ons, and
the app (PM4K included) is updated by PM4K TV's own updater. Settings and menu
entries that only make sense inside a full Kodi are removed.

Every edit checks that what it changes is there exactly once, so a PM4K update
that moves something fails the build instead of silently doing nothing.
"""
import os
import re


class PatchError(Exception):
    pass


# Settings removed from PM4K's settings window (by id).
REMOVED_SETTINGS = [
    'kiosk.mode',               # "Start Plex On Kodi Startup": the app always starts in PM4K
    'kiosk.delay',              # delay for the above
    'ensure_lastused',          # position in Kodi's add-on list
    'exit_default_is_quit',     # Exit vs Quit Kodi: leaving PM4K always closes the app
    'path_mapping',             # direct play from SMB/NFS shares: compiled out of PM4K TV
    'onss_library_back_home',   # CoreELEC screensaver workaround
    'subtitle_download_fallback',  # Kodi subtitle add-ons: none in PM4K TV
    'subtitle_download_from',   # only one source left (Plex)
    'calculate_oshash',         # OpenSubtitles hash for Kodi subtitle add-ons
    'use_external_audio',       # external audio files: needs path mapping
    'path_mapping_indicators',  # path mapping is compiled out
    'audio_channels_kodi',      # Kodi's channel setting is not reachable in the app
    'use_alternate_seek2',      # CoreELEC/webOS seek workarounds, not needed on Android TV
    'seek_back_on_start',
    'initial_seek_blackout',
    'resume_seek_behind',
    'resume_seek_behind_pause',
    'resume_seek_behind_after',
    'resume_seek_behind_onlydp',
    'action_on_wake',           # "Restart PM4K" would close the app
    'dump_config',              # developer option
    'addon_path',               # About: file system paths and PM4K's own updater
    'userdata_path',
    'service_status',
    'i_last_update_check',
]

# Kodi settings PM4K TV shows in PM4K's settings (Kodi's own menus are hidden).
KODI_SETTINGS_CODE = r'''


def _pm4ktv_kodi_get(kodi_id, default=None):
    try:
        res = json.loads(xbmc.executeJSONRPC(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "Settings.GetSettingValue", "params": {"setting": kodi_id}})))
        return res["result"]["value"]
    except Exception:
        return default


def _pm4ktv_kodi_set(kodi_id, value):
    xbmc.executeJSONRPC(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "Settings.SetSettingValue",
                                    "params": {"setting": kodi_id, "value": value}}))


class KodiBoolSetting(BoolSetting):
    """A Kodi setting (stored by Kodi, not PM4K). Hidden while Kodi hides it."""
    def __init__(self, kodi_id, label, default):
        BoolSetting.__init__(self, 'pm4ktv.' + kodi_id, label, default,
                             show_cb=lambda: _pm4ktv_kodi_get(kodi_id) is not None)
        self.kodi_id = kodi_id

    def get(self, *args, **kwargs):
        value = _pm4ktv_kodi_get(self.kodi_id)
        return self.default if value is None else bool(value)

    def set(self, val, skip_get=False):
        _pm4ktv_kodi_set(self.kodi_id, bool(val))
        self.emit_events(self.ID, val)


class KodiOptionsSetting(OptionsSetting):
    def __init__(self, kodi_id, label, default, options):
        OptionsSetting.__init__(self, 'pm4ktv.' + kodi_id, label, default, options,
                                show_cb=lambda: _pm4ktv_kodi_get(kodi_id) is not None)
        self.kodi_id = kodi_id

    def get(self, *args, **kwargs):
        value = _pm4ktv_kodi_get(self.kodi_id)
        return self.default if value is None else value

    def set(self, val, skip_get=False):
        _pm4ktv_kodi_set(self.kodi_id, val)
        self.emit_events(self.ID, val)
'''

KODI_VIDEO_SETTINGS = r'''                KodiOptionsSetting('videoplayer.adjustrefreshrate', 'Match display refresh rate', 2, (
                    (0, 'Off'), (2, 'On start/stop'), (1, 'Always'), (3, 'On start'),
                )).description('Switch the TV to the frame rate of the video (e.g. 24p for films) so motion is '
                               'smooth. Default: On start/stop.'),
                KodiBoolSetting('videoplayer.convertdovi', 'Dolby Vision: play profile 7 as 8.1', True).description(
                    'UHD Blu-ray Dolby Vision (profile 7) is converted to profile 8.1, which TV boxes can play, '
                    'instead of falling back to HDR10. Default: On.'),
'''

KODI_AUDIO_SETTINGS = r'''                KodiBoolSetting('audiooutput.passthrough', 'Audio passthrough', False).description(
                    'Send Dolby/DTS audio untouched to your receiver or soundbar, then turn on the formats it '
                    'supports below. Leave off when the TV speakers are used.'),
                KodiBoolSetting('audiooutput.ac3passthrough', 'Passthrough: Dolby Digital (AC3)', True),
                KodiBoolSetting('audiooutput.eac3passthrough', 'Passthrough: Dolby Digital Plus (E-AC3, Atmos)', False),
                KodiBoolSetting('audiooutput.truehdpassthrough', 'Passthrough: Dolby TrueHD (Atmos)', False),
                KodiBoolSetting('audiooutput.dtspassthrough', 'Passthrough: DTS', False),
                KodiBoolSetting('audiooutput.dtshdpassthrough', 'Passthrough: DTS-HD / DTS:X', False),
'''


# Lift (percent of screen height) that puts subtitles just above PM4K's OSD,
# whose panel starts at y=752 of 1080.
SUBTITLE_LIFT = 27


# Injected into PM4K's kodigui.py (see apply()).
SCORE_HELPER = """import threading\n\n\ndef _pm4ktv_score_text(ds):
    found = []
    for val, img in (('rating', 'ratingImage'), ('audienceRating', 'audienceRatingImage')):
        try:
            v = getattr(ds, val, None)
            v = v.asFloat() if hasattr(v, 'asFloat') else float(v or 0)
        except Exception:
            v = 0
        if not v or v <= 0:
            continue
        src = str(getattr(ds, img, '') or '').lower()
        if src.startswith('imdb://'):
            found.append((0, '[COLOR FFF5C518][B]IMDb[/B][/COLOR] {:.1f}'.format(v), ''))
        elif src.startswith('rottentomatoes://'):
            kind = src.rsplit('.', 1)[-1]
            critic = kind in ('ripe', 'rotten', 'certified')
            if kind not in ('ripe', 'rotten', 'certified', 'upright', 'spilled'):
                kind = 'ripe' if v >= 6 else 'rotten'
            pct = int(round(v * 10)) if v <= 10 else int(round(v))
            # tomato = critics (Tomatometer), popcorn = audience (Popcornmeter)
            found.append((5 if critic else 1, '[B]{}%[/B]'.format(pct),
                          'script.plex/ratings/rottentomatoes/image.rating.{}.png'.format(kind)))
        elif src.startswith('themoviedb://') or src.startswith('tmdb://'):
            found.append((2, '[COLOR FF01B4E4][B]TMDb[/B][/COLOR] {:.1f}'.format(v), ''))
        elif src.startswith('thetvdb://') or src.startswith('tvdb://'):
            found.append((3, '[COLOR FF6CD491][B]TVDb[/B][/COLOR] {:.1f}'.format(v), ''))
        else:
            found.append((6, '[COLOR FFFF8A1F][B]Plex[/B][/COLOR] {:.1f}'.format(v), ''))
    if not found:
        return '', ''
    best = sorted(found, key=lambda f: f[0])[0]
    return best[1], best[2]


def _pm4ktv_set(mli, score):
    text, icon = score
    if text or mli.properties.get('pm4ktv.score'):
        mli.setProperty('pm4ktv.score', text)
    if icon or mli.properties.get('pm4ktv.score_icon'):
        mli.setProperty('pm4ktv.score_icon', icon)


_pm4ktv_show_scores = {}
_pm4ktv_waiting = {}
_pm4ktv_lock = threading.Lock()
_pm4ktv_queue = []
_pm4ktv_worker = [None]


def _pm4ktv_show_worker():
    while True:
        with _pm4ktv_lock:
            if not _pm4ktv_queue:
                _pm4ktv_worker[0] = None
                return
            key, ds = _pm4ktv_queue.pop(0)
        try:
            score = _pm4ktv_score_text(ds.show())
        except Exception:
            score = ('', '')
        with _pm4ktv_lock:
            _pm4ktv_show_scores[key] = score
            waiting = _pm4ktv_waiting.pop(key, [])
        for mli, src in waiting:
            try:
                if score[0] and mli.dataSource is src:
                    _pm4ktv_set(mli, score)
            except Exception:
                pass


def _pm4ktv_parent_score(mli, ds):
    # Plex has no ratings for seasons (and some episodes): use the show's score.
    kind = str(getattr(ds, 'type', '') or '')
    if kind == 'season':
        key = getattr(ds, 'parentKey', '')
    elif kind == 'episode':
        key = getattr(ds, 'grandparentKey', '')
    else:
        return
    key = str(key or '')
    if not key or not hasattr(ds, 'show'):
        return
    key = str(getattr(getattr(ds, 'server', None), 'uuid', '') or '') + key
    with _pm4ktv_lock:
        if key in _pm4ktv_show_scores:
            score = _pm4ktv_show_scores[key]
            if score[0]:
                _pm4ktv_set(mli, score)
            return
        if key not in _pm4ktv_waiting:
            _pm4ktv_waiting[key] = []
            _pm4ktv_queue.append((key, ds))
        _pm4ktv_waiting[key].append((mli, ds))
        if _pm4ktv_worker[0] is None:
            _pm4ktv_worker[0] = threading.Thread(target=_pm4ktv_show_worker, name='pm4ktv-scores')
            _pm4ktv_worker[0].daemon = True
            _pm4ktv_worker[0].start()


def _pm4ktv_score(mli, ds):
    try:
        score = _pm4ktv_score_text(ds) if ds is not None else ('', '')
        _pm4ktv_set(mli, score)
        if not score[0] and ds is not None:
            _pm4ktv_parent_score(mli, ds)
    except Exception:
        pass
"""


def _po_strings(path):
    """{id: text} from a Kodi strings.po (msgctxt "#id" / msgid, with
    continuation lines and escapes)."""
    import ast
    out, ctx, cur, field = {}, None, None, None
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines() + ['']
    for line in lines:
        line = line.strip()
        if line.startswith('msgctxt '):
            ctx = ast.literal_eval(line[8:])
            field = 'ctx'
        elif line.startswith('msgid '):
            cur = ast.literal_eval(line[6:])
            field = 'id'
        elif line.startswith('"') and field == 'id':
            cur += ast.literal_eval(line)
        else:
            if field == 'id' and ctx and ctx.startswith('#') and ctx[1:].isdigit():
                out[int(ctx[1:])] = cur
            if not line.startswith('msgstr'):
                ctx = None
            field = None if not line.startswith('msgstr') else 'str'
    return out

def _replace_once(text, old, new, where):
    n = text.count(old)
    if n != 1:
        raise PatchError('{}: expected 1 match, found {}: {!r}'.format(where, n, old[:70]))
    return text.replace(old, new)


def _remove_setting(text, setting_id, where, removed=None):
    """Remove one `XxxSetting('id', ...)...,` element (with chained calls such
    as .description(...) and a trailing `if ... else None`) from a tuple."""
    m = list(re.finditer(r"\b\w*Setting\(\s*'{}'".format(re.escape(setting_id)), text))
    if len(m) != 1:
        raise PatchError('{}: setting {} found {} times'.format(where, setting_id, len(m)))
    start = m[0].start()
    # Walk forward over the balanced expression up to the comma that ends the element.
    depth, i, quote = 0, start, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == '\\':
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in '\'"':
            quote = c
        elif c in '([{':
            depth += 1
        elif c in ')]}':
            if depth == 0:
                break  # end of the enclosing tuple: element without trailing comma
            depth -= 1
        elif c == ',' and depth == 0:
            i += 1
            break
        i += 1
    else:
        raise PatchError('{}: unbalanced expression for {}'.format(where, setting_id))
    element = text[start:i].strip().rstrip(',')
    if removed is not None:
        removed.append(element)
    # Remove the element and the whitespace before it on its line.
    line_start = text.rfind('\n', 0, start) + 1
    if text[line_start:start].strip() == '':
        start = line_start
        end = i
        if end < len(text) and text[end] == '\n':
            end += 1
        else:
            # keep following text on its own line
            while end < len(text) and text[end] in ' \t':
                end += 1
            if end < len(text) and text[end] == '\n':
                end += 1
    else:
        end = i
    return text[:start] + text[end:]


def apply(pm4k_dir, version_file_hint='special://xbmc/addons/service.pm4ktv/resources/build.json'):
    def edit(rel, fn):
        path = os.path.join(pm4k_dir, rel)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        text = fn(text, rel)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    # Files PM4K TV adds to PM4K (pm4k/ in this repo).
    extra = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pm4k')
    for root, dirs, files in os.walk(extra):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for name in files:
            if name.endswith('.pyc'):
                continue
            src = os.path.join(root, name)
            dst = os.path.join(pm4k_dir, os.path.relpath(src, extra))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(src, 'rb') as f, open(dst, 'wb') as g:
                g.write(f.read())

    # "By Weighted Rating" library sort (Bayesian average of TMDb votes,
    # pm4k/lib/pm4ktv_weighted.py). Only offered when the build has a TMDb key.
    edit('lib/_included_packages/plexnet/plexlibrary.py', lambda t, w: _replace_once(
        t, "        self._applyBoolFilters(args, bool_filters, type_)\n\n"
           "        if args:\n"
           "            path += util.joinArgs(args, '?' not in path)\n\n"
           "        return plexobjects.listItems(self.server, path, tag_fallback=tag_fallback,",
        "        self._applyBoolFilters(args, bool_filters, type_)\n\n"
        "        if sort and sort[0] == 'pm4ktv.weighted':  # PM4K TV\n"
        "            from lib import pm4ktv_weighted\n"
        "            return pm4ktv_weighted.items(self, path, args, start, size, sort[1] == 'desc')\n\n"
        "        if args:\n"
        "            path += util.joinArgs(args, '?' not in path)\n\n"
        "        return plexobjects.listItems(self.server, path, tag_fallback=tag_fallback,", w))

    def library(t, w):
        entry = ("        'pm4ktv.weighted': {'title': 'By Weighted Rating (TMDb)', 'display': 'Weighted Rating',\n"
                 "                            'defSortDesc': True},\n")
        t = _replace_once(t, "    'movie': {\n        'titleSort':", "    'movie': {\n" + entry + "        'titleSort':", w)
        t = _replace_once(t, "    'show': {\n        'titleSort':", "    'show': {\n" + entry + "        'titleSort':", w)
        t = _replace_once(t, "            searchTypes = ['titleSort', 'year', 'originallyAvailableAt', 'rating', 'audienceRating', 'userRating',\n"
                             "                           'contentRating', 'duration',",
                          "            searchTypes = ['titleSort', 'year', 'originallyAvailableAt', 'rating', 'audienceRating'] + \\\n"
                          "                _pm4ktv_weighted_sort() + ['userRating',\n"
                          "                           'contentRating', 'duration',", w)
        t = _replace_once(t, "            searchTypes = ['titleSort', 'year', 'originallyAvailableAt', 'rating', 'audienceRating', 'userRating',\n"
                             "                           'contentRating', 'unviewedLeafCount',",
                          "            searchTypes = ['titleSort', 'year', 'originallyAvailableAt', 'rating', 'audienceRating'] + \\\n"
                          "                _pm4ktv_weighted_sort() + ['userRating',\n"
                          "                           'contentRating', 'unviewedLeafCount',", w)
        t = _replace_once(t, "\nSORT_KEYS = {\n",
                          "\ndef _pm4ktv_weighted_sort():\n"
                          "    try:\n"
                          "        from lib import pm4ktv_weighted\n"
                          "        return ['pm4ktv.weighted'] if pm4ktv_weighted.available() else []\n"
                          "    except Exception:\n"
                          "        return []\n\n\n"
                          "SORT_KEYS = {\n", w)
        return t
    edit('lib/windows/library.py', library)

    # PM4K's own updater and its settings are off: PM4K TV ships PM4K updates
    # itself. PM4K already hides all of that when it was installed "from a Kodi
    # repository", so use that switch.
    edit('lib/kodi_util.py', lambda t, w: _replace_once(
        t, 'FROM_KODI_REPOSITORY = ADDON.getAddonInfo(\'name\') == "PM4K for Plex"',
        'FROM_KODI_REPOSITORY = True  # PM4K TV: updates come with the app', w))

    def settings(t, w):
        # Removed settings leave the menu but keep existing in a section that is
        # never listed: PM4K reads their defaults from the setting objects, and
        # without them e.g. resuming a video failed (v0.1.13).
        hidden = []
        for sid in REMOVED_SETTINGS:
            t = _remove_setting(t, sid, w, hidden)
        t = _replace_once(t, "        'about': (\n",
                          "        'pm4ktv_hidden': (\n            '', (\n" +
                          ''.join('                {},\n'.format(e) for e in hidden) +
                          "            )\n        ),\n        'about': (\n", w)
        t = _replace_once(t, "\n\nclass InfoSetting(BasicSetting):", KODI_SETTINGS_CODE + "\n\nclass InfoSetting(BasicSetting):", w)
        t = _replace_once(t, "            T(32053, 'Video'), (\n", "            T(32053, 'Video'), (\n" + KODI_VIDEO_SETTINGS, w)
        # Intro once per series (PM4K TV)
        t = _replace_once(t, "                BoolUserSetting(\n                    'auto_skip_credits', T(32526, 'Auto Skip Credits'), False\n",
                          "                BoolUserSetting(\n"
                          "                    'pm4ktv_intro_once', 'Watch the intro once per series', False\n"
                          "                ).description(\n"
                          "                    'Show the intro of the first episode you watch of a series, then skip it on '\n"
                          "                    'the following episodes. Starts over when you haven\\'t watched that series for '\n"
                          "                    '6 hours. Only for episodes that have an intro marker.'\n"
                          "                ),\n"
                          "                BoolUserSetting(\n                    'auto_skip_credits', T(32526, 'Auto Skip Credits'), False\n", w)
        # Troubleshooting entries at the top of System (PM4K TV). Not in About:
        # PM4K's About list can't be focused.
        t = _replace_once(t, "            T(33600, 'System'), (\n",
                          "            T(33600, 'System'), (\n"
                          "                PM4KTVActionSetting('pm4ktv_show_report', 'Show start-up measurement', 'show_report').description(\n"
                          "                    'Shows the result of Measure start-up speed: how long each step took and the '\n"
                          "                    'slowest parts. Take photos of it and pass them on.'),\n"
                          "                PM4KTVActionSetting('pm4ktv_upload_log', 'Upload log', 'upload_log').description(\n"
                          "                    'Uploads the log (sign-in tokens, passwords and e-mail addresses removed) and '\n"
                          "                    'shows a short code to pass on when reporting a problem.'),\n"
                          "                PM4KTVProfileSetting('pm4ktv_profile', 'Measure start-up speed', False).description(\n"
                          "                    'Measures where the time goes during the next start of the app and writes it '\n"
                          "                    'to the log, then turns itself off. Use Upload log afterwards.'),\n", w)
        t = _replace_once(t, "\n\nclass InfoSetting(BasicSetting):",
                          "\n\nclass PM4KTVProfileSetting(BoolSetting):\n"
                          "    def set(self, val, skip_get=False):\n"
                          "        BoolSetting.set(self, val, skip_get)\n"
                          "        # Kodi's detailed log for the measured start (shows Kodi's own steps)\n"
                          "        _pm4ktv_kodi_set('debug.showloginfo', bool(val))\n"
                          "\n\nclass PM4KTVActionSetting(BasicSetting):\n"
                          "    type = 'BUTTON'\n\n"
                          "    def __init__(self, ID, label, action):\n"
                          "        BasicSetting.__init__(self, ID, label, None)\n"
                          "        self.action = action\n\n"
                          "    def valueLabel(self):\n"
                          "        return ''\n\n"
                          "    def run(self):\n"
                          "        from lib import pm4ktv_tools\n"
                          "        getattr(pm4ktv_tools, self.action)()\n"
                          "\n\nclass InfoSetting(BasicSetting):", w)
        t = _replace_once(t, "        elif setting.type == 'BUTTON':\n            self.buttonDialog(mli, setting)\n",
                          "        elif setting.type == 'BUTTON':\n"
                          "            setting.run() if hasattr(setting, 'run') else self.buttonDialog(mli, setting)\n", w)
        # Turning passthrough on/off shows/hides the per-format switches.
        t = _replace_once(t, "        mli.setProperty('checkbox.checked', setting.get() and '1' or '')\n",
                          "        mli.setProperty('checkbox.checked', setting.get() and '1' or '')\n"
                          "        if getattr(setting, 'kodi_id', '') == 'audiooutput.passthrough':  # PM4K TV\n"
                          "            pos = self.settingsList.getSelectedPos()\n"
                          "            self.showSettings(self.lastSection)\n"
                          "            self.settingsList.setSelectedItemByPos(pos)\n", w)
        t = _replace_once(t, "            T(32931, 'Audio/Subtitles'), (\n", "            T(32931, 'Audio/Subtitles'), (\n" + KODI_AUDIO_SETTINGS, w)
        # Sleep event: an Android TV app can't reboot, power off or suspend the device.
        t = _replace_once(t, "                     ('quit', T(32704, 'Quit Kodi')), ('reboot', T(32426, 'Reboot')),\n"
                             "                     ('shutdown', T(32423, 'Shutdown')),\n"
                             "                     ('hibernate', T(32425, 'Hibernate')), ('suspend', T(32424, 'Suspend')),\n"
                             "                     ('cecstandby', T(32705, 'CEC Standby')), ('logoff', T(32421, 'Sign Out')))\n",
                          "                     ('logoff', T(32421, 'Sign Out')))\n", w)
        # Labels that talk about Kodi as if the user were in Kodi.
        t = _replace_once(t, "T(33613, 'Kodi Buffer Size (MB)')", "'Buffer Size (MB)'", w)
        t = _replace_once(t, "T(32922, 'Kodi Cache Readfactor')", "'Cache Read Factor'", w)
        t = _replace_once(t, "T(32955, 'Use Kodi keyboard for searching')", "'Use the full-screen keyboard for searching'", w)
        # About: PM4K TV's version instead of Kodi's.
        t = _replace_once(t, "InfoSetting('kodi_version', T(32055, 'Kodi Version'), xbmc.getInfoLabel('System.BuildVersion')),",
                          "InfoSetting('kodi_version', 'PM4K TV Version', _pm4ktv_version()),", w)
        t = _replace_once(t, "class Settings(object):\n",
                          "def _pm4ktv_version():\n"
                          "    try:\n"
                          "        import json\n"
                          "        with open(util.translatePath({!r})) as f:\n"
                          "            return json.load(f).get('version', '?')\n"
                          "    except Exception:\n"
                          "        return '?'\n\n\n"
                          "class Settings(object):\n".format(version_file_hint), w)
        return t
    edit('lib/windows/settings.py', settings)

    def home(t, w):
        # User menu: no "Minimize" (it would show Kodi's Home, which closes the app).
        t = _replace_once(t, "        items.append(kodigui.ManagedListItem(T(32924, 'Minimize'), data_source='minimize'))\n",
                          '', w)
        # Exit dialog: Exit or Cancel. No "Quit Kodi" toggle, no Minimize.
        t = _replace_once(t, "            modifier == \"exit\" and lBtnExit or lBtnQuit,\n"
                             "            T(32924, 'Minimize'),\n"
                             "            T(32337, 'Cancel'),\n"
                             "            action_callback=actionCallback\n",
                          "            lBtnExit,\n"
                          "            None,\n"
                          "            T(32337, 'Cancel'),\n", w)
        # Exit: go to the Android home screen at once and let PM4K shut down in
        # the background (it shows a busy screen meanwhile). service.pm4ktv
        # quits the app when PM4K is done, or after a few seconds at the latest.
        exiting = ("xbmc.executebuiltin('SetProperty(pm4ktv.exiting,1,home)'); "
                   "xbmc.executebuiltin('Minimize')  # PM4K TV\n")
        t = _replace_once(t, "                        elif ex.button == 0:\n"
                             "                            self._shuttingDown = True\n",
                          "                        elif ex.button == 0:\n"
                          "                            " + exiting +
                          "                            self._shuttingDown = True\n", w)
        t = _replace_once(t, "        elif option == 'exit':\n"
                             "            self._shuttingDown = True\n",
                          "        elif option == 'exit':\n"
                          "            " + exiting +
                          "            self._shuttingDown = True\n", w)
        t = _replace_once(t, "        modifier = util.getSetting('exit_default_is_quit') and \"quit\" or \"exit\"\n",
                          "        modifier = \"exit\"\n", w)
        return t
    edit('lib/windows/home.py', home)

    # Subtitles rise above the player OSD while it is shown and drop back when
    # it hides (PM4KTVSubtitleLift builtin, patches/0001-subtitle-lift-above-osd).
    def seekdialog(t, w):
        t = _replace_once(t, "    def showOSD(self, focusButton=True):\n"
                             "        self.setProperty('show.OSD', '1')\n",
                          "    def showOSD(self, focusButton=True):\n"
                          "        self.setProperty('show.OSD', '1')\n"
                          "        xbmc.executebuiltin('PM4KTVSubtitleLift(%d)')  # PM4K TV\n" % SUBTITLE_LIFT, w)
        t = _replace_once(t, "        self.setProperty('show.OSD', '')\n        if closing:\n",
                          "        self.setProperty('show.OSD', '')\n"
                          "        xbmc.executebuiltin('PM4KTVSubtitleLift(0)')  # PM4K TV\n"
                          "        if closing:\n", w)
        t = _replace_once(t, "    def doClose(self, delete=False, **kw):\n"
                             "        util.DEBUG_LOG(\"SeekDialog: Closing\")\n",
                          "    def doClose(self, delete=False, **kw):\n"
                          "        util.DEBUG_LOG(\"SeekDialog: Closing\")\n"
                          "        xbmc.executebuiltin('PM4KTVSubtitleLift(0)')  # PM4K TV\n", w)
        return t
    # Screen timing: '[PM4K TV screen]' lines with the time from a window being
    # created to its first set-up being done (Settings -> System -> Show
    # start-up measurement lists them).
    def kodigui_timing(t, w):
        t = _replace_once(t, "    def __init__(self):\n        self.isOpen = True\n",
                          "    def __init__(self):\n        self.isOpen = True\n"
                          "        self._pm4ktv_t0 = time.time()  # PM4K TV: screen timing\n", w)
        t = _replace_once(t, "                if hasattr(self, \"onFirstInit\"):\n                    self.onFirstInit()\n                self.finishedInit = True\n",
                          "                if hasattr(self, \"onFirstInit\"):\n                    self.onFirstInit()\n                self.finishedInit = True\n"
                          "                _pm4ktv_screen(self)\n", w)
        t = _replace_once(t, "            plexapp.util.APP.on('close.dialogs', self.onCloseSignal)\n            self.onFirstInit()\n",
                          "            plexapp.util.APP.on('close.dialogs', self.onCloseSignal)\n            self.onFirstInit()\n"
                          "            _pm4ktv_screen(self)\n", w)
        t = _replace_once(t, "\nLAST_BG_URL = None\n",
                          "\ndef _pm4ktv_screen(win):\n"
                          "    try:\n"
                          "        t0 = getattr(win, '_pm4ktv_t0', None)\n"
                          "        if t0:\n"
                          "            xbmc.log('[PM4K TV screen] {:6.2f}s  {}'.format(time.time() - t0, win.__class__.__name__),\n"
                          "                     xbmc.LOGINFO)\n"
                          "    except Exception:\n"
                          "        pass\n\n"
                          "\nLAST_BG_URL = None\n", w)
        if '\nimport time\n' not in t:
            t = _replace_once(t, "\nimport threading\n", "\nimport threading\nimport time\n", w)
        return t
    edit('lib/windows/kodigui.py', kodigui_timing)

    # Speed: PM4K's own background service only does kiosk start and PM4K's
    # self-update, both off in PM4K TV, but it imports all of PM4K at every
    # start while the app itself is starting. Not started any more.
    edit('addon.xml', lambda t, w: _replace_once(
        t, '    <extension point="xbmc.service" library="service.py" />\n', '', w))

    # Speed: the subtitle "Native languages" list was built from the full ISO
    # 639 table at every start (~0.5 s on a Chromecast with Google TV). It is
    # computed here, at build time.
    def native_languages(t, w):
        import sys as _sys
        _sys.path.insert(0, os.path.join(pm4k_dir, 'lib', '_included_packages'))
        dont_write, _sys.dont_write_bytecode = _sys.dont_write_bytecode, True  # no stray .pyc in the APK
        try:
            from iso639 import languages
            langs = [(b, a) for a, b in sorted([(l.name, l.part2t) for l in languages if l.part1])]
        finally:
            _sys.path.pop(0)
            _sys.dont_write_bytecode = dont_write
        return _replace_once(t, "                    [(b, a) for a, b in sorted([(l.name, l.part2t) for l in languages if l.part1])]",
                             "                    {!r}  # PM4K TV: precomputed".format(langs), w)
    edit('lib/windows/settings.py', native_languages)

    # Speed: T() asked Kodi for every PM4K text (ADDON.getLocalizedString, ~2 ms
    # each on a Chromecast with Google TV; 335 of them just to import the
    # settings at start-up). PM4K TV only has English, so the texts are put in
    # a Python dict at build time and looked up directly.
    strings = _po_strings(os.path.join(pm4k_dir, 'resources/language/resource.language.en_gb/strings.po'))
    with open(os.path.join(pm4k_dir, 'lib/pm4ktv_strings.py'), 'w', encoding='utf-8') as f:
        f.write('# Generated by PM4K TV from strings.po (en_gb) at build time.\nSTRINGS = {\n')
        for sid in sorted(strings):
            f.write('    {}: {!r},\n'.format(sid, strings[sid]))
        f.write('}\n')
    edit('lib/i18n.py', lambda t, w: _replace_once(
        t, "def T(ID, eng=''):\n    s = ADDON.getLocalizedString(ID)\n",
        "try:\n    from .pm4ktv_strings import STRINGS as _PM4KTV_STRINGS  # PM4K TV\n"
        "except ImportError:\n    _PM4KTV_STRINGS = {}\n\n\n"
        "def T(ID, eng=''):\n"
        "    s = _PM4KTV_STRINGS.get(ID)\n"
        "    if s is not None:\n"
        "        return s\n"
        "    s = ADDON.getLocalizedString(ID)\n", w))
    print('pm4k_patches: {} English strings built in'.format(len(strings)))

    # Speed: PM4K asked Kodi on every DEBUG_LOG call whether Kodi's debug
    # logging is on. That costs ~12 ms per call on a Chromecast with Google TV
    # (0.44 s of the start-up alone, and more on every screen). Ask every 10 s.
    def logging_py(t, w):
        t = _replace_once(t, "_SHUTDOWN = False\n",
                          "_SHUTDOWN = False\n"
                          "_PM4KTV_KODI_DEBUG = [0.0, False]\n\n\n"
                          "def _pm4ktv_kodi_debug():\n"
                          "    # PM4K TV: Kodi's debug log has no switch in the app; PM4K's own\n"
                          "    # 'Debug Logging' setting decides (Kodi's flag is used for measuring).\n"
                          "    return False\n", w)
        t = _replace_once(t, "    if not addonSettings.debug and not xbmc.getCondVisibility('System.GetBool(debug.showloginfo)'):\n",
                          "    if not addonSettings.debug and not _pm4ktv_kodi_debug():  # PM4K TV\n", w)
        return t
    edit('lib/logging.py', logging_py)

    # Troubleshooting: start-up timing marks, optional profiling, log upload
    # (pm4k/lib/pm4ktv_tools.py).
    def default_py(t, w):
        t = _replace_once(t, "from __future__ import absolute_import\n",
                          "from __future__ import absolute_import\n"
                          "from lib import pm4ktv_tools  # PM4K TV: start-up timing (first, for the start time)\n", w)
        t = _replace_once(t, "                from lib import main\n",
                          "                from lib import main\n"
                          "                pm4ktv_tools.mark('PM4K modules loaded')\n", w)
        return t
    edit('default.py', default_py)

    def main_py(t, w):
        t = _replace_once(t, "            render_templates(force=force_render)\n",
                          "            render_templates(force=force_render)\n"
                          "        from lib import pm4ktv_tools\n"
                          "        pm4ktv_tools.mark('templates ready')\n", w)
        t = _replace_once(t, "    util.DEBUG_LOG('[ STARTED: {0} ----",
                          "    from lib import pm4ktv_tools\n"
                          "    pm4ktv_tools.start_profile()\n"
                          "    util.DEBUG_LOG('[ STARTED: {0} ----", w)
        t = _replace_once(t, "            if plex.init(local=util.getSetting('local_mode', False)):\n",
                          "            if plex.init(local=util.getSetting('local_mode', False)):\n"
                          "                pm4ktv_tools.mark('signed in, server selected')\n", w)
        return t
    edit('lib/main.py', main_py)

    def home_ready(t, w):
        return _replace_once(t, "            self.setBoolProperty('loading.content', False)\n\n"
                                "            on_home = self.lastSection and self.lastSection.key is None\n",
                             "            self.setBoolProperty('loading.content', False)\n"
                             "            if is_home:  # PM4K TV\n"
                             "                from lib import pm4ktv_tools\n"
                             "                pm4ktv_tools.mark('home ready')\n\n"
                             "            on_home = self.lastSection and self.lastSection.key is None\n", w)
    edit('lib/windows/home.py', home_ready)

    def seekdialog_intro(t, w):
        t = _replace_once(t, "                    self.autoSkipIntro = (self.bingeMode and not firstEp) or pbs.auto_skip_intro\n",
                          "                    self.autoSkipIntro = (self.bingeMode and not firstEp) or pbs.auto_skip_intro\n"
                          "                    if not self.autoSkipIntro and util.getUserSetting('pm4ktv_intro_once', False):\n"
                          "                        self.autoSkipIntro = _pm4ktv_intro_seen(self.player.video)  # PM4K TV\n", w)
        t = _replace_once(t, "\nfrom plexnet import plexapp\n",
                          "\nfrom plexnet import plexapp\n\n"
                          "_pm4ktv_intro_times = {}\n\n\n"
                          "def _pm4ktv_intro_seen(video):\n"
                          "    \"\"\"PM4K TV: True when an episode of this series started in the last 6 hours\n"
                          "    (its intro has been seen), and remember this one.\"\"\"\n"
                          "    try:\n"
                          "        key = str(video.grandparentRatingKey or '')\n"
                          "    except Exception:\n"
                          "        key = ''\n"
                          "    if not key:\n"
                          "        return False\n"
                          "    now = time.time()\n"
                          "    episode = str(getattr(video, 'ratingKey', '') or '')\n"
                          "    last = _pm4ktv_intro_times.get(key)\n"
                          "    if last and last[0] == episode:\n"
                          "        # same episode set up again (transcode seek, resume): same answer\n"
                          "        _pm4ktv_intro_times[key] = (episode, last[1], now)\n"
                          "        return last[1]\n"
                          "    skip = last is not None and now - last[2] < 6 * 3600\n"
                          "    _pm4ktv_intro_times[key] = (episode, skip, now)\n"
                          "    return skip\n", w)
        return t
    edit('lib/windows/seekdialog.py', seekdialog_intro)

    # One score on every poster: ListItem.Property(pm4ktv.score) holds the
    # ready-made badge text (shown by theme.score_badges). Source priority:
    # IMDb, Rotten Tomatoes audience score, TMDb, TVDb, Rotten Tomatoes
    # Tomatometer (share of positive reviews, inflated by few reviews), then any other rating Plex has for the item.
    def kodigui(t, w):
        t = _replace_once(t, "class ManagedListItem(object):\n", SCORE_HELPER + "\n\nclass ManagedListItem(object):\n", w)
        # Library views fill their (placeholder) items later by assigning
        # mli.dataSource, so make that assignment update the badge as well.
        t = _replace_once(t, "    __slots__ = (\"_listItem\", \"dataSource\", \"properties\",",
                          "    __slots__ = (\"_listItem\", \"_dataSource\", \"properties\",", w)
        t = _replace_once(t, "    def __nonzero__(self):\n        return self._valid\n",
                          "    def __nonzero__(self):\n        return self._valid\n\n"
                          "    @property\n"
                          "    def dataSource(self):\n"
                          "        return self._dataSource\n\n"
                          "    @dataSource.setter\n"
                          "    def dataSource(self, value):\n"
                          "        self._dataSource = value\n"
                          "        if getattr(self, '_valid', False):\n"
                          "            _pm4ktv_score(self, value)\n", w)
        t = _replace_once(t, "        if properties:\n"
                             "            for k, v in properties.items():\n"
                             "                self.setProperty(k, v)\n\n"
                             "    def __nonzero__(self):\n",
                          "        if properties:\n"
                          "            for k, v in properties.items():\n"
                          "                self.setProperty(k, v)\n\n"
                          "        _pm4ktv_score(self, data_source)\n\n"
                          "    def __nonzero__(self):\n", w)
        return t
    edit('lib/windows/kodigui.py', kodigui)

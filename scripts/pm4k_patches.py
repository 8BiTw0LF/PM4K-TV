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
]


# Lift (percent of screen height) that puts subtitles just above PM4K's OSD,
# whose panel starts at y=752 of 1080.
SUBTITLE_LIFT = 27


# Injected into PM4K's kodigui.py (see apply()).
SCORE_HELPER = """def _pm4ktv_score_text(ds):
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
            found.append((0, '[COLOR FFF5C518][B]IMDb[/B][/COLOR] {:.1f}'.format(v)))
        elif src.startswith('rottentomatoes://'):
            critic = 'ripe' in src or 'rotten' in src
            pct = int(round(v * 10)) if v <= 10 else int(round(v))
            found.append((1 if critic else 2, '[COLOR FFFA320A][B]RT[/B][/COLOR] {}%'.format(pct)))
        elif src.startswith('themoviedb://') or src.startswith('tmdb://'):
            found.append((3, '[COLOR FF01B4E4][B]TMDb[/B][/COLOR] {:.1f}'.format(v)))
        elif src.startswith('thetvdb://') or src.startswith('tvdb://'):
            found.append((4, '[COLOR FF6CD491][B]TVDb[/B][/COLOR] {:.1f}'.format(v)))
        else:
            found.append((5, '[COLOR FFFF8A1F][B]Plex[/B][/COLOR] {:.1f}'.format(v)))
    if not found:
        return ''
    return sorted(found, key=lambda f: f[0])[0][1]


def _pm4ktv_score(mli, ds):
    try:
        text = _pm4ktv_score_text(ds) if ds is not None else ''
        if text or mli.properties.get('pm4ktv.score'):
            mli.setProperty('pm4ktv.score', text)
    except Exception:
        pass
"""


def _replace_once(text, old, new, where):
    n = text.count(old)
    if n != 1:
        raise PatchError('{}: expected 1 match, found {}: {!r}'.format(where, n, old[:70]))
    return text.replace(old, new)


def _remove_setting(text, setting_id, where):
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

    # PM4K's own updater and its settings are off: PM4K TV ships PM4K updates
    # itself. PM4K already hides all of that when it was installed "from a Kodi
    # repository", so use that switch.
    edit('lib/kodi_util.py', lambda t, w: _replace_once(
        t, 'FROM_KODI_REPOSITORY = ADDON.getAddonInfo(\'name\') == "PM4K for Plex"',
        'FROM_KODI_REPOSITORY = True  # PM4K TV: updates come with the app', w))

    def settings(t, w):
        for sid in REMOVED_SETTINGS:
            t = _remove_setting(t, sid, w)
        # Subtitle downloads: Plex only (no Kodi subtitle add-ons).
        t = _replace_once(t, "                        ('ask', T(33694, 'Ask')),\n"
                             "                        ('plex', 'Plex'),\n"
                             "                        ('kodi', 'Kodi'),\n",
                          "                        ('plex', 'Plex'),\n", w)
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
    edit('lib/windows/seekdialog.py', seekdialog)

    # One score on every poster: ListItem.Property(pm4ktv.score) holds the
    # ready-made badge text (shown by theme.score_badges). Source priority:
    # IMDb, Rotten Tomatoes (critics, then audience), TMDb, TVDb, then any
    # other rating Plex has for the item.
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

# coding=utf-8
"""PM4K TV: subtitles come on by themselves, in the language of the place the box is in.

PM4K only shows subtitles the Plex server has selected: none by default, or
often English ones. PM4K TV picks the subtitle itself:

* the language comes from the box's time zone (Europe/Copenhagen -> Danish), or
  from Settings -> Audio/Subtitles -> Automatic subtitles. Nothing is looked up online.
* order: that language, then subtitles without a language ("Unknown"; most often
  the local ones someone added), then what the server selected, then English
* no subtitles when the audio is in that language, or in one of the "Native languages"
* what the user picks in the app always wins, also after a restart; switching
  subtitles off holds for the rest of the film or series until the app is restarted
"""
from __future__ import absolute_import

SETTING = 'pm4ktv_auto_subtitles'
CHOICES = 'pm4ktv_subtitle_choices'   # the user's own picks: [[ratingKey, stream id], ...]
MAX_CHOICES = 300

# code used by Plex (ISO 639-2/T): (two-letter code, name, other codes)
LANGUAGES = {
    'ara': ('ar', 'Arabic', ()), 'bul': ('bg', 'Bulgarian', ()), 'cat': ('ca', 'Catalan', ()),
    'ces': ('cs', 'Czech', ('cze',)), 'dan': ('da', 'Danish', ()), 'deu': ('de', 'German', ('ger',)),
    'ell': ('el', 'Greek', ('gre',)), 'eng': ('en', 'English', ()), 'est': ('et', 'Estonian', ()),
    'fas': ('fa', 'Persian', ('per',)), 'fin': ('fi', 'Finnish', ()), 'fra': ('fr', 'French', ('fre',)),
    'heb': ('he', 'Hebrew', ('iw',)), 'hin': ('hi', 'Hindi', ()), 'hrv': ('hr', 'Croatian', ('scr',)),
    'hun': ('hu', 'Hungarian', ()), 'ind': ('id', 'Indonesian', ('in',)), 'isl': ('is', 'Icelandic', ('ice',)),
    'ita': ('it', 'Italian', ()), 'jpn': ('ja', 'Japanese', ()), 'kor': ('ko', 'Korean', ()),
    'lav': ('lv', 'Latvian', ()), 'lit': ('lt', 'Lithuanian', ()), 'msa': ('ms', 'Malay', ('may',)),
    'nld': ('nl', 'Dutch', ('dut',)), 'nor': ('no', 'Norwegian', ('nob', 'nno', 'nb', 'nn')),
    'pol': ('pl', 'Polish', ()), 'por': ('pt', 'Portuguese', ('pob', 'pb')), 'ron': ('ro', 'Romanian', ('rum',)),
    'rus': ('ru', 'Russian', ()), 'slk': ('sk', 'Slovak', ('slo',)), 'slv': ('sl', 'Slovenian', ()),
    'spa': ('es', 'Spanish', ()), 'srp': ('sr', 'Serbian', ('scc',)), 'swe': ('sv', 'Swedish', ()),
    'tha': ('th', 'Thai', ()), 'tur': ('tr', 'Turkish', ()), 'ukr': ('uk', 'Ukrainian', ()),
    'vie': ('vi', 'Vietnamese', ()), 'zho': ('zh', 'Chinese', ('chi',)),
}
ALIASES = {}
for _code, (_two, _name, _others) in LANGUAGES.items():
    for _alias in (_code, _two) + _others:
        ALIASES[_alias] = _code

# Time zones by the language of the place. Places with several languages
# (Belgium, Switzerland, Canada...) are left to the device language.
ZONES = {
    'dan': 'Europe/Copenhagen Atlantic/Faroe Atlantic/Faeroe America/Godthab America/Nuuk',
    'swe': 'Europe/Stockholm', 'nor': 'Europe/Oslo Arctic/Longyearbyen Atlantic/Jan_Mayen',
    'fin': 'Europe/Helsinki Europe/Mariehamn', 'isl': 'Atlantic/Reykjavik Iceland',
    'deu': 'Europe/Berlin Europe/Busingen Europe/Vienna Europe/Vaduz', 'nld': 'Europe/Amsterdam',
    'fra': 'Europe/Paris Europe/Monaco Indian/Reunion America/Martinique America/Guadeloupe America/Cayenne',
    'ita': 'Europe/Rome Europe/San_Marino Europe/Vatican',
    'spa': 'Europe/Madrid Atlantic/Canary Africa/Ceuta America/Mexico_City America/Cancun America/Merida '
           'America/Monterrey America/Tijuana America/Hermosillo America/Chihuahua America/Mazatlan '
           'America/Bogota America/Lima America/Santiago America/Caracas America/Guayaquil America/La_Paz '
           'America/Montevideo America/Asuncion America/Buenos_Aires America/Cordoba America/Panama '
           'America/Costa_Rica America/Guatemala America/El_Salvador America/Tegucigalpa America/Managua '
           'America/Santo_Domingo America/Havana',
    'por': 'Europe/Lisbon Portugal Atlantic/Madeira Atlantic/Azores America/Sao_Paulo America/Bahia '
           'America/Fortaleza America/Recife America/Manaus America/Belem America/Cuiaba America/Campo_Grande '
           'America/Porto_Velho America/Rio_Branco America/Maceio America/Araguaina Africa/Luanda Africa/Maputo',
    'eng': 'Europe/London Europe/Dublin Europe/Jersey Europe/Guernsey Europe/Isle_of_Man Europe/Gibraltar '
           'America/New_York America/Chicago America/Denver America/Los_Angeles America/Phoenix America/Detroit '
           'America/Anchorage America/Boise Pacific/Honolulu America/Jamaica Pacific/Auckland',
    'pol': 'Europe/Warsaw Poland', 'ces': 'Europe/Prague', 'slk': 'Europe/Bratislava', 'hun': 'Europe/Budapest',
    'ron': 'Europe/Bucharest', 'bul': 'Europe/Sofia', 'ell': 'Europe/Athens Asia/Nicosia', 'hrv': 'Europe/Zagreb',
    'slv': 'Europe/Ljubljana', 'srp': 'Europe/Belgrade', 'est': 'Europe/Tallinn', 'lav': 'Europe/Riga',
    'lit': 'Europe/Vilnius', 'ukr': 'Europe/Kiev Europe/Kyiv', 'rus': 'Europe/Moscow Europe/Samara '
           'Asia/Yekaterinburg Asia/Novosibirsk Asia/Vladivostok Asia/Krasnoyarsk Asia/Irkutsk',
    'tur': 'Europe/Istanbul Asia/Istanbul Turkey', 'heb': 'Asia/Jerusalem Asia/Tel_Aviv', 'fas': 'Asia/Tehran',
    'ara': 'Asia/Riyadh Asia/Kuwait Asia/Qatar Asia/Bahrain Asia/Baghdad Asia/Amman Asia/Beirut Asia/Damascus '
           'Asia/Muscat Asia/Aden Africa/Cairo Africa/Tripoli Africa/Tunis Africa/Algiers Africa/Casablanca',
    'jpn': 'Asia/Tokyo', 'kor': 'Asia/Seoul', 'zho': 'Asia/Shanghai Asia/Taipei Asia/Hong_Kong Asia/Macau',
    'tha': 'Asia/Bangkok', 'vie': 'Asia/Ho_Chi_Minh Asia/Saigon', 'ind': 'Asia/Jakarta Asia/Makassar Asia/Jayapura',
}

# What languages call themselves, for subtitles that only say so in their title.
NATIVE_NAMES = {
    'dansk': 'dan', 'svensk': 'swe', 'svenska': 'swe', 'norsk': 'nor', 'suomi': 'fin', 'deutsch': 'deu',
    'nederlands': 'nld', 'francais': 'fra', u'fran\xe7ais': 'fra', 'italiano': 'ita', 'espanol': 'spa',
    u'espa\xf1ol': 'spa', 'portugues': 'por', u'portugu\xeas': 'por', 'polski': 'pol', 'engelsk': 'eng',
}
NO_LANGUAGE = ('', 'und', 'unk', 'mis', 'mul', 'xx', 'zxx', 'unknown', 'none')

IMAGE_CODECS = ('pgs', 'hdmv_pgs_subtitle', 'vobsub', 'dvd_subtitle', 'dvb_subtitle')

_detected = []
_off = set()       # films/series the user switched subtitles off for
_choices = []      # one dict once loaded: ratingKey -> id of the subtitle the user picked
_picked = {}       # ratingKey -> id of the automatically picked stream
_synced = set()
_applying = [False]


def _log(msg):
    try:
        from lib import util
        util.LOG('PM4K TV subtitles: ' + msg)
    except Exception:
        pass


def normalize(code):
    code = str(code or '').strip().lower().replace('_', '-').split('-')[0]
    return ALIASES.get(code, code)


def _property(name):
    """An Android system property, '' when it can't be read."""
    try:
        import ctypes
        buf = ctypes.create_string_buffer(92)
        ctypes.CDLL('libc.so').__system_property_get(name.encode(), buf)
        if buf.value:
            return buf.value.decode('utf-8', 'ignore')
    except Exception:
        pass
    try:
        import subprocess
        return subprocess.check_output(['/system/bin/getprop', name]).decode('utf-8', 'ignore').strip()
    except Exception:
        return ''


def locationLanguage():
    """Language of the place the box is in, '' when unknown."""
    if not _detected:
        zone = _property('persist.sys.timezone')
        lang = ''
        for code, zones in ZONES.items():
            if zone in zones.split() or (code == 'spa' and zone.startswith('America/Argentina/')) \
                    or (code == 'eng' and zone.startswith(('Australia/', 'America/Indiana/', 'America/Kentucky/'))):
                lang = code
                break
        locale = ''
        if not lang:
            locale = _property('persist.sys.locale') or _property('ro.product.locale')
            lang = normalize(locale)
            if lang not in LANGUAGES:
                lang = ''
        _log('time zone {!r}, device language {!r} -> {!r}'.format(zone, locale, lang))
        _detected.append(lang)
    return _detected[0]


def language():
    """The language to show subtitles in, '' when automatic subtitles are off."""
    from lib import util
    value = util.getSetting(SETTING, 'location') or 'location'
    if value == 'off':
        return ''
    return locationLanguage() if value == 'location' else value


def options():
    """For the setting in PM4K's settings."""
    here = LANGUAGES.get(locationLanguage())
    names = sorted((v[1], k) for k, v in LANGUAGES.items())
    return tuple([('location', 'By location ({})'.format(here[1] if here else 'unknown')),
                  ('off', 'Off (follow my Plex account)')] + [(k, name) for name, k in names])


def nativeLanguages(native, account):
    """Languages that need no subtitles. With automatic subtitles this is the
    chosen language instead of the Plex account's audio language. An account set
    to always show subtitles keeps them."""
    lang = language()
    if not lang or getattr(account, 'autoSelectSubtitle', 0) == 2:
        return None
    native = set(native)
    native.update(alias for alias, code in ALIASES.items() if code == lang)
    return native


def _title_key(video):
    return str(video.get('grandparentRatingKey') or video.ratingKey)


def _userChoices():
    if not _choices:
        import json
        from lib import util
        try:
            _choices.append(dict(json.loads(util.getSetting(CHOICES, '') or '[]')))
        except Exception:
            _choices.append({})
    return _choices[0]


def userChoice(video, stream):
    """Called for every subtitle selection; ours and PM4K's own don't count."""
    if _applying[0]:
        return
    try:
        choices = _userChoices()
        key = str(video.ratingKey)
        choices.pop(key, None)
        if str(stream.id) == '0':
            _off.add(_title_key(video))
        else:
            _off.discard(_title_key(video))
            choices[key] = str(stream.id)
            while len(choices) > MAX_CHOICES:
                del choices[next(iter(choices))]
        import json
        from lib import util
        util.setSetting(CHOICES, json.dumps([[k, v] for k, v in choices.items()]))
    except Exception as e:
        _log('could not remember the choice: {!r}'.format(e))


def _titles(stream):
    return ' '.join(str(getattr(stream, a, '') or '') for a in ('title', 'displayTitle', 'extendedDisplayTitle')).lower()


def streamLanguage(stream):
    """Three-letter code, '' when neither the language nor the title tells."""
    code = normalize(stream.languageCode)
    if code not in NO_LANGUAGE:
        return code
    import re
    for word in re.findall(r'\w+', _titles(stream), re.U):
        if word in NATIVE_NAMES:
            return NATIVE_NAMES[word]
        for lang, (_two, name, _others) in LANGUAGES.items():
            if word == name.lower():
                return lang
    return ''


def _best(video, lang):
    from plexnet import util as pnUtil
    sdh_pref = getattr(pnUtil.ACCOUNT, 'subtitlesSDH', 0) in (1, 2)
    found = []
    for pos, s in enumerate(video.subtitleStreams):
        title = _titles(s)
        if streamLanguage(s) != lang or s.forced_subtitle or 'comment' in title:
            continue
        sdh = s.hearingImpaired.asBool() or 'sdh' in title
        image = str(s.codec or '').lower() in IMAGE_CODECS
        found.append(((sdh != sdh_pref, image, pos), s))
    return min(found, key=lambda f: f[0])[1] if found else None


def auto(video, current):
    """The subtitle to show, given `current`: the one PM4K would show."""
    try:
        lang = language()
        if not lang or not video.subtitleStreams or _title_key(video) in _off:
            return current
        full = current is not None and not current.forced_subtitle
        if full and streamLanguage(current) == lang:
            return current
        chosen = _userChoices().get(str(video.ratingKey))
        if chosen:
            if current is not None and str(current.id) == chosen:
                return current
            for s in video.subtitleStreams:
                if str(s.id) == chosen:
                    reselect(video, s)
                    return s
            # that subtitle is gone from the server: choose again
        audio = video.selectedAudioStream(fallback=True)
        if audio is None:
            return current
        spoken = normalize(audio.languageCode)
        from lib import util
        if spoken == lang or spoken in [normalize(c) for c in util.getSetting('disable_subtitle_languages') or []]:
            return current
        stream = _best(video, lang) or _best(video, '')
        if stream is None and current is None and spoken != 'eng':
            stream = _best(video, 'eng')
        if stream is None or (current is not None and str(stream.id) == str(current.id)):
            return current
        _log('{} audio, showing {} ({}) instead of {}'.format(
            spoken or 'unknown', streamLanguage(stream) or 'unknown', stream.id,
            'none' if current is None else streamLanguage(current) or 'unknown'))
        reselect(video, stream)
        _picked[str(video.ratingKey)] = str(stream.id)
        return stream
    except Exception as e:
        _log('failed: {!r}'.format(e))
        return current


def reselect(video, stream):
    """Select a subtitle without it counting as the user's choice."""
    _applying[0] = True
    try:
        video.selectStream(stream, sync_to_server=False)
    finally:
        _applying[0] = False


def beforePlayback(video):
    """Tell the server about the automatic pick, so the subtitle is also there
    when the server has to convert the video. Playback never waits long for it."""
    try:
        stream = video.selectedSubtitleStream()
        if stream is None or _picked.get(str(video.ratingKey)) != str(stream.id) or str(stream.id) in _synced:
            return
        from plexnet import plexrequest
        server = video.getServer()
        path = '/library/parts/{}?subtitleStreamID={}'.format(video.mediaChoice.part.id, stream.id)
        if server.supportsFeature('allPartsStreamSelection'):
            path += '&allParts=1'
        response = plexrequest.PlexRequest(server, path, 'PUT').getPostWithTimeout(3)
        if response is not None:
            _synced.add(str(stream.id))
            response.close()
    except Exception as e:
        _log('could not tell the server: {!r}'.format(e))

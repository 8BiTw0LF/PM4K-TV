# -*- coding: utf-8 -*-
"""
PM4K TV: "By Weighted Rating" library sort.

A plain average rewards titles with very few votes (two 9/10 votes beat two
thousand 8/10 votes). This sort uses a Bayesian average, the formula IMDb uses
for its Top 250:

    weighted = v / (v + m) * R + m / (v + m) * C

    R = the title's average TMDb rating
    v = the number of TMDb votes for the title
    m = votes needed before a title's own average counts fully
        (the 25th percentile of the vote counts in the list, 20..200)
    C = the average rating of the titles in the list that have at least m votes

Plex does not hand out vote counts, so they come from TMDb (key baked into the
build as service.pm4ktv/resources/build.json "tmdb_key"). Results are cached
on the device for 30 days, so each title is looked up once.
"""
from __future__ import absolute_import

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
import xbmc
import xbmcgui
import xbmcvfs

from plexnet import plexobjects

SORT_KEY = 'pm4ktv.weighted'
CACHE_DAYS = 30
LIST_TTL = 600

_lock = threading.Lock()
_lists = {}
_cache = None
_cache_dirty = False
_key = [None]


def log(msg, level=xbmc.LOGINFO):
    xbmc.log('[PM4K TV weighted] {}'.format(msg), level)


def api_key():
    if _key[0] is None:
        try:
            with open(xbmcvfs.translatePath('special://xbmc/addons/service.pm4ktv/resources/build.json')) as f:
                _key[0] = json.load(f).get('tmdb_key') or ''
        except Exception:
            _key[0] = ''
    return _key[0]


def available():
    return bool(api_key())


def _cache_path():
    base = xbmcvfs.translatePath('special://profile/addon_data/script.plexmod')
    if not os.path.isdir(base):
        os.makedirs(base)
    return os.path.join(base, 'pm4ktv_tmdb.json')


def _load_cache():
    global _cache
    if _cache is None:
        try:
            with open(_cache_path()) as f:
                _cache = json.load(f)
        except Exception:
            _cache = {}
    return _cache


def _save_cache():
    global _cache_dirty
    if not _cache_dirty:
        return
    try:
        tmp = _cache_path() + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(_cache, f)
        os.replace(tmp, _cache_path())
        _cache_dirty = False
    except Exception as e:
        log('could not save cache: {}'.format(e), xbmc.LOGWARNING)


def _ids(elem):
    """TMDb lookup for a Plex list element: ('movie'|'tv', 'tmdb'|'imdb'|'tvdb', id)."""
    kind = 'tv' if elem.attrib.get('type') == 'show' else 'movie'
    found = {}
    for g in elem.findall('Guid'):
        gid = g.attrib.get('id', '')
        if '://' in gid:
            src, val = gid.split('://', 1)
            found[src] = val
    guid = elem.attrib.get('guid', '')
    for src in ('tmdb', 'imdb', 'tvdb'):
        if src not in found and '{}://'.format(src) in guid:
            found[src] = guid.split('://', 1)[1].split('?')[0]
    for src in ('tmdb', 'imdb', 'tvdb'):
        if found.get(src):
            return kind, src, found[src]
    return None


def _get(url, params):
    params = dict(params, api_key=api_key())
    for attempt in range(4):
        r = requests.get(url, params=params, timeout=15)
        if r.status_code == 429:
            time.sleep(1 + attempt * 2)
            continue
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()
    return None


def _fetch(ids):
    kind, src, val = ids
    if src == 'tmdb':
        data = _get('https://api.themoviedb.org/3/{}/{}'.format(kind, val), {})
    else:
        res = _get('https://api.themoviedb.org/3/find/{}'.format(val), {'external_source': src + '_id'})
        lst = (res or {}).get('tv_results' if kind == 'tv' else 'movie_results') or []
        data = lst[0] if lst else None
    if not data:
        return [0.0, 0]
    return [float(data.get('vote_average') or 0), int(data.get('vote_count') or 0)]


def _ratings(elems):
    """{cache key: (average, votes)} for the elements, fetching what is missing."""
    global _cache_dirty
    cache = _load_cache()
    now = int(time.time())
    want, keys = {}, {}
    for e in elems:
        ids = _ids(e)
        if not ids:
            continue
        ck = '{}:{}:{}'.format(*ids)
        keys[id(e)] = ck
        hit = cache.get(ck)
        if not hit or now - hit[2] > CACHE_DAYS * 86400:
            want[ck] = ids

    if want:
        progress = xbmcgui.DialogProgressBG()
        progress.create('PM4K TV', 'Fetching ratings from TMDb...')
        done = [0]

        def job(item):
            ck, ids = item
            try:
                avg, votes = _fetch(ids)
            except Exception as ex:
                log('TMDb lookup {} failed: {}'.format(ck, ex), xbmc.LOGWARNING)
                return
            with _lock:
                cache[ck] = [avg, votes, now]
                done[0] += 1
                if done[0] % 10 == 0:
                    progress.update(int(done[0] * 100 / len(want)), 'PM4K TV',
                                    'Fetching ratings from TMDb ({}/{})'.format(done[0], len(want)))

        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(job, list(want.items())))
        finally:
            progress.close()
        _cache_dirty = True
        _save_cache()

    out = {}
    for e in elems:
        hit = cache.get(keys.get(id(e), ''))
        if hit and hit[1] > 0:
            out[id(e)] = (hit[0], hit[1])
    return out


def _order(elems, desc):
    ratings = _ratings(elems)
    if ratings:
        votes = sorted(v for _, v in ratings.values())
        m = min(200, max(20, votes[len(votes) // 4]))
        # mean of the titles with enough votes, so a few lucky titles don't lift it
        solid = [r for r, v in ratings.values() if v >= m] or [r for r, _ in ratings.values()]
        c = sum(solid) / float(len(solid))
    else:
        m, c = 1, 0

    def weighted(e):
        hit = ratings.get(id(e))
        if not hit:
            return None
        r, v = hit
        return v / float(v + m) * r + m / float(v + m) * c

    scored = [(weighted(e), (e.attrib.get('titleSort') or e.attrib.get('title') or '').lower(), e) for e in elems]
    rated = [s for s in scored if s[0] is not None]
    unrated = [s for s in scored if s[0] is None]
    rated.sort(key=lambda s: s[1])
    rated.sort(key=lambda s: s[0], reverse=desc)
    unrated.sort(key=lambda s: s[1])
    log('sorted {} titles ({} without TMDb rating), m={}, C={:.2f}'.format(len(elems), len(unrated), m, c))
    return [s[2] for s in rated + unrated]


def items(section, path, args, start, size, desc):
    """LibrarySection.items() for the weighted sort: the whole list is fetched
    once (with Guids), ordered here, and served in the requested slices."""
    args = dict(args)
    args.pop('sort', None)
    args.pop('X-Plex-Container-Start', None)
    args.pop('X-Plex-Container-Size', None)
    args['includeGuids'] = 1
    from plexnet import util as plexutil
    full = path + plexutil.joinArgs(args, '?' not in path)
    ck = (section.server.uuid, full, desc)

    with _lock:
        entry = _lists.get(ck)
        if entry and time.time() - entry[0] > LIST_TTL:
            entry = None
    if entry is None:
        build_lock = _lists.setdefault(('lock',) + ck, threading.Lock())
        with build_lock:
            with _lock:
                entry = _lists.get(ck)
            if entry is None or time.time() - entry[0] > LIST_TTL:
                data = section.server.query(full)
                elems = list(data) if data is not None else []
                entry = (time.time(), data, _order(elems, desc))
                with _lock:
                    _lists[ck] = entry

    _, data, ordered = entry
    if size is None:
        chunk = ordered
    else:
        start = int(start or 0)
        chunk = ordered[start:start + int(size)]
    container = plexobjects.PlexContainer(data, full, section.server, full)
    result = plexobjects.listItems(section.server, full, data=chunk, container=container,
                                   not_cachable=True)
    result.totalSize = plexobjects.PlexValue(str(len(ordered)))
    return result

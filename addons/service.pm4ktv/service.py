# -*- coding: utf-8 -*-
"""
PM4K-TV first-run service.

On the very first launch it turns on PM4K's own kiosk/auto-start setting and starts
PM4K, so the app opens straight into Plex. It only does this once: if the user later
turns "Start Plex On Kodi Startup" off in PM4K, that choice is respected.
"""
import os

import xbmc
import xbmcaddon
import xbmcvfs

ADDON_ID = 'service.pm4ktv'
MARKER = 'special://profile/addon_data/{}/first_run_done'.format(ADDON_ID)


def log(msg):
    xbmc.log('[{}] {}'.format(ADDON_ID, msg), xbmc.LOGINFO)


def pm4k_busy():
    for prop in ('running', 'started', 'waiting_for_start'):
        if xbmc.getInfoLabel('Window(10000).Property(script.plex.{})'.format(prop)):
            return True
    return False


def main():
    marker = xbmcvfs.translatePath(MARKER)
    if os.path.exists(marker):
        return

    try:
        pm4k = xbmcaddon.Addon('script.plexmod')
    except RuntimeError:
        log('script.plexmod not available, nothing to do')
        return

    pm4k.setSetting('kiosk.mode', 'true')
    pm4k.setSetting('kiosk.always', 'true')

    os.makedirs(os.path.dirname(marker), exist_ok=True)
    with open(marker, 'w') as f:
        f.write('1')
    log('first run: enabled PM4K auto-start')

    # PM4K's own service may have read kiosk.mode before we set it. Give it a moment,
    # then start PM4K ourselves unless it is already on its way.
    monitor = xbmc.Monitor()
    if monitor.waitForAbort(3):
        return
    if not pm4k_busy():
        log('starting PM4K')
        xbmc.executebuiltin('RunScript(script.plexmod,2)')


if __name__ == '__main__':
    main()

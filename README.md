# PM4K-TV

A lightweight Plex client for **TV boxes and TVs running Android TV, Google TV or
Fire TV**, built from a stripped-down Kodi core with [PM4K / PlexMod for Kodi](https://github.com/pannal/plex-for-kodi)
as the only user interface.

> **Made for TV boxes and TVs only**, operated with a remote. Phones and tablets are
> not supported: there is no touch control and no portrait layout.

## ⬇️ Download

| | Downloader code | Direct link |
|---|---|---|
| **Google TV, Chromecast, Onn, Fire TV and most other TV boxes** (32-bit) | **`7075400`** | [pm4k-tv-armeabi-v7a.apk](https://raw.githubusercontent.com/8BiTw0LF/PM4K-TV/downloads/pm4k-tv-armeabi-v7a.apk) |
| **Nvidia Shield and new 64-bit devices** (64-bit) | **`7736199`** | [pm4k-tv-arm64-v8a.apk](https://raw.githubusercontent.com/8BiTw0LF/PM4K-TV/downloads/pm4k-tv-arm64-v8a.apk) |

Open the **Downloader** app on your TV, type the code, install. Not sure? Use
**7075400**: it runs on every device. Details: [Install](#install).

## What you get

The app opens straight into PM4K and plays through Kodi's player, which gives you:

* **Dolby Vision profile 7** (UHD Blu-ray rips) converted on the fly to profile 8.1,
  so devices without P7 support play it as Dolby Vision instead of falling back to HDR10.
  The official Plex app does not do this.
* Dolby Vision profile 5 and 8.1 through the device's own decoder.
* TrueHD/Atmos and DTS-HD MA/DTS:X passthrough to an AV receiver.
* Refresh-rate matching (23.976/24p), on by default.
* Direct play of almost everything, with ASS/SSA subtitles rendered locally (libass)
  instead of being burned in by server transcoding.
* AV1 with a software fallback (dav1d) on devices without an AV1 decoder.

> PM4K-TV is not made by or affiliated with Plex Inc. or Team Kodi. "Plex" and "Kodi"
> are trademarks of their owners.
>
> This product uses the TMDB API but is not endorsed or certified by TMDB.

## Install

### Android TV / Google TV / Fire TV: Downloader app

1. Install **Downloader** by AFTVnews from Google Play / Amazon Appstore.
2. Allow Downloader to install unknown apps (Settings → Apps / Security → *Install unknown apps*).
3. Open Downloader and enter the code for your device:

| Device | Downloader code |
|---|---|
| **Google TV** (Chromecast with Google TV, Google TV Streamer, Onn), **Fire TV**, most Android TV boxes and TVs | **`7075400`** |
| **Nvidia Shield** and newer devices with a 64-bit system | **`7736199`** |

The codes always point to the newest release.

### Direct links

| Device | APK |
|---|---|
| 64-bit (arm64-v8a) | https://raw.githubusercontent.com/8BiTw0LF/PM4K-TV/downloads/pm4k-tv-arm64-v8a.apk |
| 32-bit (armeabi-v7a), runs everywhere | https://raw.githubusercontent.com/8BiTw0LF/PM4K-TV/downloads/pm4k-tv-armeabi-v7a.apk |

Almost all Google TV and Android TV devices run a 32-bit system, even on a 64-bit
chip, and cannot install the 64-bit APK ("App not installed"). The 32-bit APK runs
everywhere, including the Shield. PM4K TV installs next to Kodi and does not
touch an existing Kodi installation.

The app opens straight into PM4K; Kodi's own menus are never shown. Leaving PM4K
closes the app.

## Look

PM4K TV has its own theme, in the colours of its icon: deep purple and orange
throughout PM4K and the dialogs it uses, rounded posters, cards, menus and dialogs, and a purple
gradient where there is no artwork ([`scripts/theme.py`](scripts/theme.py)).

## Automatic subtitles

Subtitles come on by themselves in the language of the country the box is set to
(its time zone; nothing is looked up online) when the audio is in another language,
also when the Plex server has selected another one. Subtitles without a language
come next, and English is the fallback. What you pick yourself is remembered. Change the language or switch it off in Settings →
Audio/Subtitles → *Automatic subtitles* ([`pm4ktv_subtitles.py`](pm4k/lib/pm4ktv_subtitles.py)).

## Lightweight by design

PM4K only needs Kodi's player, audio engine, Python and HTTP stack. Everything else
is compiled out or removed so the app also runs well on old boxes and TVs:

* **Compiled out:** UPnP/DLNA, AirPlay/AirTunes, web server and remote-control event
  server, Zeroconf/mDNS, SMB and NFS, Blu-ray/DVD/optical disc support, colour
  management (LCMS2), XSLT. See [`config/cmake-options.txt`](config/cmake-options.txt).
* **Libraries not built:** libbluray, udfread, libmicrohttpd, libgcrypt, libxslt,
  libplist, libshairplay, MariaDB, Samba. See [`config/depends-exclude.txt`](config/depends-exclude.txt).
* **Removed add-ons:** the Kodi add-on repository (no background repository refresh),
  version check, web interface, all library scrapers, game controllers, weather
  icons, CD-ripping encoders and the PIL/pycryptodome Python modules.
  See [`config/addons-remove.txt`](config/addons-remove.txt).
* **Kodi's own UI is gone:** Kodi Home is replaced by PM4K. The Estuary skin is kept
  only for the dialogs PM4K borrows (keyboard, lists, player surface) and its fonts;
  its wallpapers, themes and all translations but English and Danish are removed.
* **Smaller binary:** everything is compiled with `-ffunction-sections`/`-fdata-sections`
  and linked with `--gc-sections`, and FFmpeg is built without muxers and with only
  the encoders Kodi needs (AC3 for passthrough, PNG/JPEG thumbnails). See
  [`config/depends-flags.env`](config/depends-flags.env).
* **Python:** dev tools, GUI toolkits and packaging tools are pruned from the bundled
  standard library ([`config/python-prune.txt`](config/python-prune.txt)).
* **Defaults** ([`config/settings-defaults.xml`](config/settings-defaults.xml)): Dolby
  Vision compatibility mode on, refresh-rate switching on start/stop, 64 MB stream
  cache, no UI sounds, Zeroconf and event server off, no add-on update checks.
* **minSdk 21** (Android 5.0), built for **arm64-v8a** and **armeabi-v7a** (many
  older TVs run a 32-bit system even on 64-bit chips).

## Updates

* **One updater for everything.** New PM4K stable versions and Kodi fixes come as
  PM4K TV releases. The app checks this repository's releases shortly after start
  and then once a day, downloads only the APK for your device's architecture and
  opens Android's installer. Nothing happens during playback.
  The first time, Android asks you to allow PM4K TV to install apps.

## Dolby Vision: what works

| Source | Result on Android |
|---|---|
| Profile 5, 8.1, 8.4 | Dolby Vision, if the device and TV support it |
| Profile 7 MEL | Converted to 8.1 → full Dolby Vision |
| Profile 7 FEL | Converted to 8.1 → Dolby Vision, but the FEL enhancement layer is dropped |

Full FEL needs CoreELEC on an Amlogic S922X-J box; no Android device can decode it.

## How it is built

Nothing from Kodi or PM4K is copied into this repository. CI fetches pinned upstream
sources ([`config/versions.env`](config/versions.env)) and transforms them:

```
scripts/fetch-sources.sh   # Kodi tag, PM4K stable zip, Python modules
scripts/prepare.py         # branding, slimming, bundling PM4K, default settings, patches/
scripts/build.sh <arch>    # Kodi depends + core + APK
```

`.github/workflows/build.yml` builds both architectures and publishes a release for
every `v*` tag. `.github/workflows/upstream.yml` checks for new PM4K and Kodi releases
every week and opens a bump PR. See [docs/MAINTAINING.md](docs/MAINTAINING.md).

## License

GPL-2.0-or-later, like Kodi and PM4K.

#!/usr/bin/env bash
# Builds a PM4K-TV APK for one architecture.
#
#   scripts/build.sh <arm64|arm> [stage]
#
# stage: all (default) | depends | kodi
# Expects sources fetched (fetch-sources.sh) and prepared (prepare.py) in $SRC,
# and ANDROID_SDK_ROOT pointing at an SDK that has the NDK from versions.env.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config/versions.env"

ARCH="${1:?usage: build.sh <arm64|arm> [all|depends|kodi]}"
STAGE="${2:-all}"
SRC="${SRC:-$ROOT/src}"
WORK="${WORK:-$ROOT/work}"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN)}"

case "$ARCH" in
  arm64) HOST=aarch64-linux-android ;;
  arm)   HOST=arm-linux-androideabi ;;
  *) echo "unknown arch $ARCH" >&2; exit 1 ;;
esac

SDK="${ANDROID_SDK_ROOT:?ANDROID_SDK_ROOT not set}"
NDK="$SDK/ndk/$ANDROID_NDK_VERSION"
[ -d "$NDK" ] || { echo "NDK $ANDROID_NDK_VERSION not installed at $NDK" >&2; exit 1; }

KODI="$SRC/kodi"
[ -f "$KODI/.pm4ktv-prepared" ] || { echo "run scripts/prepare.py first" >&2; exit 1; }

TARBALLS="$WORK/tarballs"
PREFIX="$WORK/depends"
BUILD="$WORK/build-$ARCH"
mkdir -p "$TARBALLS" "$PREFIX"

build_depends() {
  echo "==> depends ($HOST)"
  cd "$KODI/tools/depends"
  ./bootstrap
  ./configure \
    --with-tarballs="$TARBALLS" \
    --host="$HOST" \
    --with-sdk-path="$SDK" \
    --with-ndk-path="$NDK" \
    --prefix="$PREFIX" \
    --disable-debug
  make -j"$JOBS"
}

build_kodi() {
  echo "==> kodi ($HOST)"
  local opts
  opts="$(python3 "$ROOT/scripts/prepare.py" --cmake-options)"
  # Linker flags don't change the (static) depends, so the depends cache ignores
  # them; make sure a cached toolchain doesn't carry old ones into the Kodi link.
  find "$PREFIX" "$KODI/tools/depends" -maxdepth 3 \( -name 'Toolchain*.cmake' -o -name 'Makefile.include' \) \
    -exec sed -i 's/ -Wl,--exclude-libs,ALL//g' {} + 2>/dev/null || true
  # Re-run configure if depends came from cache (it writes Makefile.include).
  if [ ! -f "$KODI/tools/depends/Makefile.include" ]; then
    cd "$KODI/tools/depends"
    ./bootstrap
    ./configure --with-tarballs="$TARBALLS" --host="$HOST" --with-sdk-path="$SDK" \
      --with-ndk-path="$NDK" --prefix="$PREFIX" --disable-debug
  fi
  make -C "$KODI/tools/depends/target/cmakebuildsys" BUILD_DIR="$BUILD" CMAKE_EXTRA_ARGUMENTS="$opts"
  cd "$BUILD"
  # Kodi downloads some sources from mirrors.kodi.tv while building, which
  # sometimes fails; make picks up where it stopped.
  local try
  for try in 1 2 3; do
    make -j"$JOBS" && break
    [ "$try" = 3 ] && exit 1
    echo "make failed (attempt $try), retrying in 60s"; sleep 60
  done
  # Gradle pulls its plugins from Maven Central, which sometimes answers 429.
  local i
  for i in 1 2 3; do
    make apk && break
    [ "$i" = 3 ] && exit 1
    echo "make apk failed (attempt $i), retrying in 60s"; sleep 60
  done
  mkdir -p "$ROOT/out"
  local apk
  apk="$(find "$KODI" "$BUILD" -maxdepth 1 -name 'pm4ktvapp-*.apk' 2>/dev/null | head -n1)"
  [ -n "$apk" ] || { echo "no APK produced" >&2; exit 1; }
  local abi
  case "$ARCH" in arm64) abi=arm64-v8a ;; arm) abi=armeabi-v7a ;; esac
  echo "APK: $apk"
  # Fixed file names, so releases/latest/download/<name> (and the Downloader
  # codes pointing at it) always give the newest version.
  cp -v "$apk" "$ROOT/out/pm4k-tv-${abi}.apk"
}

case "$STAGE" in
  depends) build_depends ;;
  kodi)    build_kodi ;;
  all)     build_depends; build_kodi ;;
  *) echo "unknown stage $STAGE" >&2; exit 1 ;;
esac

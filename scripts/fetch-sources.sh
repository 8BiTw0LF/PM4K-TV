#!/usr/bin/env bash
# Fetches the pinned upstream sources from config/versions.env into $1 (default: src/).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${1:-$ROOT/src}"
# shellcheck disable=SC1091
source "$ROOT/config/versions.env"

fetch() { # <repo> <ref> <dir>
  local repo=$1 ref=$2 dir=$3
  rm -rf "$dir"; mkdir -p "$dir"
  git -C "$dir" init -q
  git -C "$dir" remote add origin "$repo"
  git -C "$dir" fetch -q --depth 1 origin "$ref"
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
  echo "fetched $repo @ $ref -> $(git -C "$dir" rev-parse --short HEAD)"
}

fetch "$KODI_REPO" "$KODI_REF" "$SRC/kodi"
# PM4K: the release zip from its stable channel.
dir="$SRC/dontpanickodi"
zip="$PM4K_KODI_FOLDER/zips/script.plexmod/script.plexmod-$PM4K_VERSION.zip"
rm -rf "$dir" "$SRC/pm4k"; mkdir -p "$dir"
git -C "$dir" init -q
git -C "$dir" remote add origin "$PM4K_CHANNEL_REPO"
git -C "$dir" sparse-checkout set --no-cone "$zip"
git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$PM4K_CHANNEL_REF"
git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
tmp="$(mktemp -d)"
unzip -q "$dir/$zip" -d "$tmp"
mv "$tmp/script.plexmod" "$SRC/pm4k"
rm -rf "$tmp"
grep -q "version=\"$PM4K_VERSION\"" "$SRC/pm4k/addon.xml" || { echo "PM4K zip version mismatch" >&2; exit 1; }
echo "fetched PM4K $PM4K_VERSION"

# repo-scripts is huge; only check out the modules we bundle.
dir="$SRC/repo-scripts"
rm -rf "$dir"; mkdir -p "$dir"
git -C "$dir" init -q
git -C "$dir" remote add origin "$REPO_SCRIPTS_REPO"
git -C "$dir" sparse-checkout set --no-cone \
  script.module.requests script.module.urllib3 script.module.idna script.module.chardet \
  script.module.certifi script.module.six script.module.kodi-six
git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$REPO_SCRIPTS_REF"
git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
echo "fetched repo-scripts @ $(git -C "$dir" rev-parse --short HEAD)"

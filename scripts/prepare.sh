#!/bin/bash
# Unpack a verified source release and put Gaian's branding into it.
# Usage: scripts/prepare.sh 153.8.0esr
set -euo pipefail
V="$1"; DIR="firefox-${V%esr}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$HERE/build" && cd "$HERE/build"
[ -d "$DIR" ] || tar -xf "$HERE/src/firefox-$V.source.tar.xz"
rm -rf "$DIR/browser/branding/gaian"
cp -r "$HERE/branding/gaian" "$DIR/browser/branding/gaian"
# Gaian's own search engine list (tools/make-search-config.py makes it)
cp "$HERE/settings/search-config-v2.json" "$DIR/services/settings/dumps/main/search-config-v2.json"
# Gaian Search's icon in the search menus (tools/make-search-icons.py makes it; patch 0006 lists it)
cp "$HERE/settings/search-icons/search-config-icons.json" "$DIR/services/settings/dumps/main/"
cp "$HERE"/settings/search-icons/search-config-icons/* "$DIR/services/settings/dumps/main/search-config-icons/"
# The public halves of Gaian's two update keys, built into the updater (patch 0009)
cp "$HERE/update-key/gaian_update_primary.der" "$HERE/update-key/gaian_update_secondary.der" "$DIR/toolkit/mozapps/update/updater/"
# Gaian Search, built in (from the add-on project; patch 0004 adds it to the build)
python3 -I "$HERE/builtin/make-builtin-addon.py" "$DIR"
# Gaian's code changes, each a small patch on Firefox's code (applied once per fresh copy)
for p in "$HERE"/patches/*.patch; do
  [ -e "$p" ] || continue
  if patch -d "$DIR" -p1 --dry-run -R -s -f < "$p" >/dev/null 2>&1; then
    echo "already applied: $(basename "$p")"
  else
    patch -d "$DIR" -p1 -s < "$p" && echo "applied: $(basename "$p")"
  fi
done
echo "Ready: $HERE/build/$DIR"

#!/bin/bash
# Make the download people get: Mozilla's packaging step, then the parts that
# sit beside the program and that step leaves out (uBlock Origin and its
# settings), then one .tar.xz and its SHA-256 checksum in release/.
# Usage: scripts/package.sh 153.8.0esr
# The unpacked copy it packs is kept in release/app/gaian: the update file is
# made from exactly that folder (tools/make-update.py), and the package checks
# run against it.
set -euo pipefail
V="$1"; DIR="firefox-${V%esr}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OBJ="${GAIAN_OBJ:-$HERE/build/obj-gaian-updater}"   # the self-updating build (mozconfig.updater)
export MOZCONFIG="${GAIAN_MOZCONFIG:-$HERE/mozconfig.updater}" MOZBUILD_STATE_PATH="$HOME/.mozbuild" PATH="$HOME/.cargo/bin:$PATH"
mkdir -p "$HERE/logs" "$HERE/release"
(cd "$HERE/build/$DIR" && ./mach --no-interactive package > "$HERE/logs/package-$(date +%Y%m%d-%H%M).log" 2>&1) \
  || { echo "Packaging failed; see the newest logs/package-*.log"; exit 1; }
TAR="$(ls -t "$OBJ"/dist/gaian-*.linux-x86_64.tar.xz | head -1)"
APP="$HERE/release/app"
python3 -I -c "import shutil, sys; shutil.rmtree(sys.argv[1], ignore_errors=True)" "$APP"
mkdir -p "$APP" && tar -xJf "$TAR" -C "$APP"
G="$APP/gaian"
# uBlock Origin (signed by Mozilla; installed into each new profile on first start) and its
# settings: the malware and phishing lists on (read by Gaian only; patch 0002)
mkdir -p "$G/distribution/extensions" "$G/distribution/managed-storage"
cp "$HERE/addons/uBlock0@raymondhill.net.xpi" "$G/distribution/extensions/"
# Gaian Search, Mozilla's signed copy, installed the same way; Firefox then updates it from addons.mozilla.org
cp "$HERE/addons/gaian-search@gaianexchange.com.xpi" "$G/distribution/extensions/"
cp "$HERE/settings/managed-storage/"*.json "$G/distribution/managed-storage/"
BUILDID="$(grep '^BuildID=' "$G/application.ini" | cut -d= -f2)"
VERSION="$(grep '^Version=' "$G/application.ini" | cut -d= -f2)"
OUT="$HERE/release/gaian-$VERSION-$BUILDID-linux-x86_64.tar.xz"
# Same bytes for the same files: fixed order, no owner names, the build's own date
tar --sort=name --owner=0 --group=0 --numeric-owner -C "$APP" -cf - gaian | xz -T4 -6 > "$OUT"
(cd "$HERE/release" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
echo "Package: $OUT ($(du -h "$OUT" | cut -f1)), version $VERSION, build $BUILDID"
cat "$OUT.sha256"

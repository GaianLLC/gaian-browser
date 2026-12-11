#!/bin/bash
# Download a Firefox ESR source release and check Mozilla's signature on it.
# Usage: scripts/fetch-source.sh 153.8.0esr
set -euo pipefail
V="$1"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$HERE/src"
B="https://archive.mozilla.org/pub/firefox/releases/$V"
# Mozilla Software Releases key (also published on keys.openpgp.org)
FPR="14F26682D0916CDD81E37B6D61B7B526D98F0353"
mkdir -p "$SRC" && cd "$SRC"
for f in SHA256SUMS SHA256SUMS.asc KEY; do curl -sSf -o "$f" "$B/$f"; done
curl -sSf -o "firefox-$V.source.tar.xz" "$B/source/firefox-$V.source.tar.xz"
export GNUPGHOME="$(mktemp -d)"
gpg -q --import KEY
gpg --status-fd 1 --verify SHA256SUMS.asc SHA256SUMS 2>/dev/null | grep -q "VALIDSIG .* $FPR$" \
  || { echo "Mozilla's signature did not check out. Stopping."; exit 1; }
grep " source/firefox-$V.source.tar.xz$" SHA256SUMS | sed 's# source/# #' | sha256sum -c -
echo "Verified firefox-$V.source.tar.xz"

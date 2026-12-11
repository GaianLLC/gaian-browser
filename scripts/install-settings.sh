#!/bin/bash
# Put Gaian's built-in add-ons and their settings next to the built program.
# (Gaian no longer uses Firefox's policy file: it made Firefox say the browser was
# "managed by your organization".)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
DIST="$HERE/build/obj-gaian/dist/bin/distribution"
rm -f "$DIST/policies.json"
mkdir -p "$DIST/extensions" "$DIST/managed-storage"
# uBlock Origin, signed by Mozilla, installed into each new profile on first start
cp "$HERE/addons/uBlock0@raymondhill.net.xpi" "$DIST/extensions/"
# Gaian Search, Mozilla's signed copy (tools/fetch-gaian-search.py), installed the same way;
# Firefox then keeps it updated from addons.mozilla.org, so a new Gaian Search needs no new browser
cp "$HERE/addons/gaian-search@gaianexchange.com.xpi" "$DIST/extensions/"
# Its settings: the malware and phishing lists on (read by Gaian only; see patch 0002)
cp "$HERE/settings/managed-storage/"*.json "$DIST/managed-storage/"
echo "Installed: uBlock Origin, Gaian Search and uBlock's settings; no policy file."

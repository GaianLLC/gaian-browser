#!/usr/bin/env python3
"""Fetch Mozilla's signed copy of Gaian Search (the public version on
addons.mozilla.org) into addons/gaian-search@gaianexchange.com.xpi, checked
against the SHA-256 checksum Mozilla publishes for it. scripts/install-settings.sh
puts it in distribution/extensions/, so Firefox installs it into each profile on
first start (and again after a browser update if it's missing) and from then on
updates it from addons.mozilla.org like any add-on.

    python3 tools/fetch-gaian-search.py            # the current public version
    python3 tools/fetch-gaian-search.py 0.5.0      # a given version (for tests)
"""
import hashlib, json, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
API = "https://addons.mozilla.org/api/v5/addons/addon/gaian-search/"
UA = {"User-Agent": "GaianBuild/1.0 (https://gaianexchange.com/bot.html)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


want = sys.argv[1] if len(sys.argv) > 1 else None
if want:
    v = json.loads(get(API + "versions/" + want + "/"))
else:
    v = json.loads(get(API))["current_version"]
algo, _, digest = v["file"]["hash"].partition(":")
if algo != "sha256":
    sys.exit(f"Mozilla gave a {algo} checksum; expected sha256")
data = get(v["file"]["url"])
if hashlib.sha256(data).hexdigest() != digest:
    sys.exit("The download doesn't match Mozilla's checksum; nothing kept.")
out = HERE / "addons" / ("gaian-search@gaianexchange.com.xpi" if not want else f"gaian-search-{want}.xpi")
out.write_bytes(data)
print(f"Gaian Search {v['version']}: {len(data):,} bytes, checksum matches Mozilla's -> {out}")

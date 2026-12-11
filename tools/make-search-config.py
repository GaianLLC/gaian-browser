#!/usr/bin/env python3
"""Make Gaian's search engine list from Firefox's packaged one:
Gaian Search (gaianexchange.com) added and made the default everywhere,
Mojeek added, Google removed.

    python3 tools/make-search-config.py build/firefox-153.8.0 settings/search-config-v2.json
"""
import json, sys
from pathlib import Path

src = Path(sys.argv[1]) / "services/settings/dumps/main/search-config-v2.json"
out = Path(sys.argv[2])
dump = json.loads(src.read_text())
records = dump["data"]
REMOVE = {"google"}
OURS = {"gaian", "mojeek"}  # added below; dropped first so running twice is safe
NEW_DEFAULT = "gaian"

mojeek = {
    "base": {
        "aliases": ["mojeek"],
        "classification": "general",
        "name": "Mojeek",
        "urls": {"search": {"base": "https://www.mojeek.com/search", "searchTermParamName": "q"}},
    },
    "id": "6a1a0e0e-0000-4000-8000-6761616e6d6a",
    "identifier": "mojeek",
    "last_modified": 1795804599000,
    "recordType": "engine",
    "schema": 1718698362015,
    "variants": [{"environment": {"allRegionsAndLocales": True}}],
}

gaian = {
    "base": {
        "aliases": ["gaian", "gs"],
        "classification": "general",
        "name": "Gaian Search",
        # Words go after "#", which browsers never send to the server
        "urls": {"search": {"base": "https://gaianexchange.com/#q={searchTerms}"}},
    },
    "id": "6a1a0e0e-0000-4000-8000-6761616e7365",
    "identifier": "gaian",
    "last_modified": 1795804599000,
    "recordType": "engine",
    "schema": 1718698362015,
    "variants": [{"environment": {"allRegionsAndLocales": True}}],
}

kept = []
for r in records:
    if r.get("recordType") == "engine" and r.get("identifier") in REMOVE | OURS:
        continue
    if r.get("recordType") == "defaultEngines":
        r["globalDefault"] = NEW_DEFAULT
        r.pop("globalDefaultPrivate", None)
        r["specificDefaults"] = [d for d in r.get("specificDefaults", [])
                                 if d.get("default") not in REMOVE and d.get("defaultPrivate") not in REMOVE]
    if r.get("recordType") == "engineOrders":
        for o in r.get("orders", []):
            o["order"] = [NEW_DEFAULT if e in REMOVE else e for e in o.get("order", [])]
    kept.append(r)
kept.append(gaian)
kept.append(mojeek)
text = json.dumps({"data": kept, "timestamp": dump.get("timestamp")}, indent=1)
assert "www.google.com/search" not in text
ids = [r["identifier"] for r in kept if r.get("recordType") == "engine"]
assert len(ids) == len(set(ids)), "two engines share a name tag"
out.write_text(text)
print(f"{len(records)} records in, {len(kept)} out; default {NEW_DEFAULT}; removed {sorted(REMOVE)}")

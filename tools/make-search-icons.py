#!/usr/bin/env python3
"""Give Gaian Search its logo in the search engine menus. Firefox ships each
engine's icon as a picture file plus an entry (with the picture's SHA-256
checksum) in its packaged icon list; this adds Gaian's.

    python3 tools/make-search-icons.py /tmp/pristine-icons.json settings/search-icons
"""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1])          # Firefox's own search-config-icons.json
out = Path(sys.argv[2])          # where Gaian's copy and picture go
dump = json.loads(src.read_text())
ICON_ID = "6a1a0e0e-0000-4000-8000-6761616e6963"
png = (HERE / "branding/gaian/default32.png").read_bytes()
record = {
    "attachment": {
        "filename": "gaian-search-32.png",
        "hash": hashlib.sha256(png).hexdigest(),
        "location": f"main-workspace/search-config-icons/{ICON_ID}.png",
        "mimetype": "image/png",
        "size": len(png),
    },
    "engineIdentifiers": ["gaian"],
    "id": ICON_ID,
    "imageSize": 32,
    "last_modified": dump["timestamp"],
    "schema": dump["data"][0]["schema"],
}
data = [r for r in dump["data"] if r.get("id") != ICON_ID] + [record]
(out / "search-config-icons").mkdir(parents=True, exist_ok=True)
(out / "search-config-icons.json").write_text(json.dumps({"data": data, "timestamp": dump["timestamp"]}, indent=1))
(out / "search-config-icons" / ICON_ID).write_bytes(png)
(out / "search-config-icons" / f"{ICON_ID}.meta.json").write_text(json.dumps(record, separators=(",", ":")))
print(f"{len(data)} icons; Gaian's is {len(png)} bytes")

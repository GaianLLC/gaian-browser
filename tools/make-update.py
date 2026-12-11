#!/usr/bin/env python3
"""Make the update file for the packaged Gaian (release/app/gaian, made by
scripts/package.sh), sign it with Gaian's update key, and write the small file
installed Gaians read to learn there is an update.

    python3 tools/make-update.py [base address]

Everything goes under release/site/gaian-browser/, laid out as it would sit on
the website:
    update/Linux_x86_64-gcc3/esr/update.xml              what the browser asks for
    update/Linux_x86_64-gcc3/esr/gaian-<version>-<build>.complete.mar
The base address (default https://gaianexchange.com/gaian-browser/) is where
that folder will be reachable; a test passes its own.

The signing key is in update-key/nssdb. This script never prints it.
"""
import hashlib, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OBJ = HERE / "build/obj-gaian"
SRC = HERE / "build/firefox-153.8.0"
APP = HERE / "release/app/gaian"
BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://gaianexchange.com/gaian-browser/").rstrip("/") + "/"
TARGET, CHANNEL, MAR_CHANNEL, KEY = "Linux_x86_64-gcc3", "esr", "gaian-esr", "gaian-update-1"


def tool(name):
    for p in (OBJ / "dist/host/bin" / name, OBJ / "dist/bin" / name):
        if p.exists():
            return p
    sys.exit(f"The build has no '{name}' tool (is the updater switched on in mozconfig?).")


def ini(key):
    for line in (APP / "application.ini").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    sys.exit(f"No {key} in the package's application.ini")


def main():
    version, build = ini("Version"), ini("BuildID")
    out = HERE / "release/site/gaian-browser/update" / TARGET / CHANNEL
    out.mkdir(parents=True, exist_ok=True)
    name = f"gaian-{version}-{build}.complete.mar"
    unsigned = out / (name + ".unsigned")
    env = {**os.environ, "MAR": str(tool("mar")), "MAR_CHANNEL_ID": MAR_CHANNEL, "MOZ_PRODUCT_VERSION": version,
           "LD_LIBRARY_PATH": str(OBJ / "dist/bin")}
    subprocess.run(["bash", str(SRC / "tools/update-packaging/make_full_update.sh"), str(unsigned), str(APP)],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    signed = out / name
    subprocess.run([str(tool("signmar")), "-d", "sql:" + str(HERE / "update-key/nssdb"), "-n", KEY, "-s", str(unsigned), str(signed)],
                   check=True, env=env)
    subprocess.run([str(tool("signmar")), "-d", "sql:" + str(HERE / "update-key/nssdb"), "-n", KEY, "-v", str(signed)], check=True, env=env)
    unsigned.unlink()
    data = signed.read_bytes()
    (out / "update.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<updates>
  <update type="minor" displayVersion="{version}" appVersion="{version}" platformVersion="{version}" buildID="{build}"
          detailsURL="https://gaianexchange.com/gaian-search/get.html">
    <patch type="complete" URL="{BASE}update/{TARGET}/{CHANNEL}/{name}" hashFunction="sha512"
           hashValue="{hashlib.sha512(data).hexdigest()}" size="{len(data)}"/>
  </update>
</updates>
""")
    print(f"Update file: {signed} ({len(data):,} bytes), version {version}, build {build}, signed and checked")
    print(f"Notice file: {out / 'update.xml'}")


if __name__ == "__main__":
    main()

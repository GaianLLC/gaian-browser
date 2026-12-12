#!/usr/bin/env python3
"""Make the update file for the packaged Gaian (release/app/gaian, made by
scripts/package.sh), sign it with Gaian's update key, and write the small file
installed Gaians read to learn there is an update.

    python3 tools/make-update.py [base address] [address of the folder holding the .mar]

Everything goes under release/site/gaian-browser/, laid out as it would sit on
the website:
    update/Linux_x86_64-gcc3/esr/update.xml              what the browser asks for
    update/Linux_x86_64-gcc3/esr/gaian-<version>-<build>.complete.mar
The base address (default https://gaianexchange.com/gaian-browser/) is where
that folder will be reachable; a test passes its own.

The update file is signed with key 1 ("gaian-update-1"), kept only on the
encrypted SSD (GAIAN_SIGNING_DB, default /media/$USER/GaianStorage/gaian-signing/nssdb);
the signing tool asks for its password, so run this in a terminal. The result is
then checked against the public half built into the browser (update-key/).
The second address is where the .mar will be downloaded from (GitHub Releases
for real releases); it defaults to the update folder itself (tests).
"""
import hashlib, os, subprocess, sys, tempfile, termios
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OBJ = Path(os.environ.get("GAIAN_OBJ") or HERE / "build/obj-gaian-updater")
SRC = Path(os.environ.get("GAIAN_SRC") or sorted((HERE / "build").glob("firefox-*"))[-1])
DB = Path(os.environ.get("GAIAN_SIGNING_DB") or f"/media/{os.environ.get('USER', '')}/GaianStorage/gaian-signing/nssdb")
APP = HERE / "release/app/gaian"
BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://gaianexchange.com/gaian-browser/").rstrip("/") + "/"
MAR_BASE = (sys.argv[2].rstrip("/") + "/") if len(sys.argv) > 2 else None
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


def typing_hidden(hide):
    """While the update is being packed nothing should be typed; if someone types
    early anyway (a password, say), don't show it on screen and throw it away."""
    if not sys.stdin.isatty():
        return
    fd = sys.stdin.fileno()
    attrs = termios.tcgetattr(fd)
    attrs[3] = attrs[3] & ~termios.ECHO if hide else attrs[3] | termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    termios.tcflush(fd, termios.TCIFLUSH)


def main():
    try:
        typing_hidden(True)
        print("Packing the update. Don't type anything until it says 'Please enter your password'.", flush=True)
        run()
    finally:
        typing_hidden(False)


def run():
    version, build = ini("Version"), ini("BuildID")
    out = HERE / "release/site/gaian-browser/update" / TARGET / CHANNEL
    out.mkdir(parents=True, exist_ok=True)
    name = f"gaian-{version}-{build}.complete.mar"
    unsigned = out / (name + ".unsigned")
    env = {**os.environ, "MAR": str(tool("mar")), "MAR_CHANNEL_ID": MAR_CHANNEL, "MOZ_PRODUCT_VERSION": version,
           "LD_LIBRARY_PATH": str(OBJ / "dist/bin")}
    signed = out / name
    if signed.exists() and signed_by_key1(signed, env):
        print(f"Already signed: {signed.name} (no password needed again)")
    else:
        pack_and_sign(unsigned, signed, env)
    write_notice(out, signed, name, version, build)


def signed_by_key1(signed, env):
    """Check the signature against the exact public half built into the browser
    (update-key/), using a throwaway key store that holds only the public halves,
    so no password is asked."""
    with tempfile.TemporaryDirectory() as t:
        certutil = str(tool("certutil"))
        subprocess.run([certutil, "-N", "-d", "sql:" + t, "--empty-password"], check=True, env=env)
        subprocess.run([certutil, "-A", "-d", "sql:" + t, "-n", "pub1", "-t", ",,",
                        "-i", str(HERE / "update-key/gaian_update_primary.der")], check=True, env=env)
        return subprocess.run([str(tool("signmar")), "-d", "sql:" + t, "-n", "pub1", "-v", str(signed)],
                              env=env).returncode == 0


def pack_and_sign(unsigned, signed, env):
    subprocess.run(["bash", str(SRC / "tools/update-packaging/make_full_update.sh"), str(unsigned), str(APP)],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    if not (DB / "key4.db").exists():
        sys.exit(f"The signing keys aren't there ({DB}): unlock the GaianStorage SSD first.")
    typing_hidden(False)   # signmar hides the password itself; anything typed early is thrown away here
    print("Signing the update with key 1. Type the key password now (nothing shows as you type):", flush=True)
    subprocess.run([str(tool("signmar")), "-d", "sql:" + str(DB), "-n", KEY, "-s", str(unsigned), str(signed)],
                   check=True, env=env)
    if not signed_by_key1(signed, env):
        sys.exit("The signed file does not match the key built into the browser. Not published.")
    unsigned.unlink()


def write_notice(out, signed, name, version, build):
    data = signed.read_bytes()
    (out / "update.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<updates>
  <update type="minor" displayVersion="{version}" appVersion="{version}" platformVersion="{version}" buildID="{build}"
          detailsURL="https://gaianexchange.com/gaian-search/get.html">
    <patch type="complete" URL="{MAR_BASE or BASE + f'update/{TARGET}/{CHANNEL}/'}{name}" hashFunction="sha512"
           hashValue="{hashlib.sha512(data).hexdigest()}" size="{len(data)}"/>
  </update>
</updates>
""")
    print(f"Update file: {signed} ({len(data):,} bytes), version {version}, build {build}, signed and checked")
    print(f"Notice file: {out / 'update.xml'}")


if __name__ == "__main__":
    main()

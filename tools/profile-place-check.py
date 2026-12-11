#!/usr/bin/env python3
"""Does an ordinary start of Gaian open the profile where it has always been?

Run after every rebuild, before the browser is used:
    python3 tools/profile-place-check.py

It makes a pretend home folder laid out like the real one (the two small
profile lists are copied, the profile folders are empty stand-ins), starts
Gaian there out of sight with no --profile, and looks at where it wrote.
The real home folder is only read, never written.

Pass: the browser used .config/mozilla/gaian/<the listed profile> and made
neither "mozilla/" nor ".mozilla/gaian" in the pretend home. It also looks
in the real home for those stray folders, which send Gaian and Firefox to
an empty profile.
"""
import configparser, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BIN = Path(os.environ.get("GAIAN_BIN") or HERE / "build/obj-gaian/dist/bin/gaian")
REAL = Path.home()
real_cfg = REAL / ".config/mozilla/gaian"

ini = configparser.ConfigParser()
ini.read(real_cfg / "profiles.ini")
listed = [ini[s]["Path"] for s in ini.sections() if s.startswith("Profile")]
default = next((ini[s]["Default"] for s in ini.sections() if s.startswith("Install")), None)
if not default:
    sys.exit("Could not read the real profile list; nothing checked.")

home = Path(tempfile.mkdtemp(prefix="gaian-pretend-home-"))
cfg = home / ".config/mozilla/gaian"
cfg.mkdir(parents=True)
for name in ("profiles.ini", "installs.ini"):
    shutil.copy2(real_cfg / name, cfg / name)
for p in listed:
    (cfg / p).mkdir()
for extra in (".mozilla/extensions", ".mozilla/thunderbird", ".mozilla/native-messaging-hosts",
              ".config/mozilla/native-messaging-hosts"):
    (home / extra).mkdir(parents=True)

env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
env["HOME"] = str(home)
proc = subprocess.Popen([str(BIN), "--headless", "about:blank"], env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
used = cfg / default / "compatibility.ini"
for _ in range(60):
    if used.exists() or (home / ".mozilla/gaian/profiles.ini").exists():
        break
    time.sleep(0.5)
time.sleep(2)
proc.terminate()
try:
    proc.wait(15)
except subprocess.TimeoutExpired:
    proc.kill()

problems = []
if not used.exists():
    problems.append("the browser did not open the listed profile in .config/mozilla/gaian")
if (home / "mozilla").exists():
    problems.append('it made a stray "mozilla" folder in the home folder')
if (home / ".mozilla/gaian").exists():
    problems.append("it made .mozilla/gaian (the old-style place) and would open an empty profile")
for stray in ("mozilla", ".mozilla/gaian", ".mozilla/firefox"):
    if (REAL / stray).exists():
        problems.append(f"the REAL home folder has ~/{stray}: browsers will look in the wrong place")

shutil.rmtree(home, ignore_errors=True)
if problems:
    print("PROBLEMS:")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print(f"Profile place: fine. An ordinary start opened .config/mozilla/gaian/{default}; no stray folders.")

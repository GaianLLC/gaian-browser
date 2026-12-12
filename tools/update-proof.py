#!/usr/bin/env python3
"""Proves Gaian's automatic update on this computer, with throwaway copies:

  1. an OLDER packaged Gaian, pointed at a test server on this computer that
     holds the update made by tools/make-update.py, finds the update, fetches
     it, checks its signature, and after closing and opening is the NEWER build;
  2. the same older Gaian, offered the same update with its signature taken
     off, refuses it and stays the older build.

    python3 tools/update-proof.py <folder with the OLDER unpacked gaian/>

The newer build and its update file are read from release/app/gaian and
release/site/gaian-browser (scripts/package.sh, tools/make-update.py). Only
the test copy is told to ask this computer instead of gaianexchange.com (a
policy file in the copy); the real package is not changed.
"""
import hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path.home() / "Projects/owned-business-addon/tools"))
import firefox_check as fc  # noqa: E402

OBJ = Path(os.environ.get("GAIAN_OBJ") or HERE / "build/obj-gaian-updater")
NEW_APP = HERE / "release/app/gaian"
SITE = HERE / "release/site/gaian-browser"
PATH_IN_SITE = "update/Linux_x86_64-gcc3/esr"
PORT = 8791


def ini(app, key):
    for line in (Path(app) / "application.ini").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    return ""


class Ranged(http.server.SimpleHTTPRequestHandler):
    """Files with byte ranges, as a real web host gives them (the updater fetches in pieces)."""
    root = "."

    def __init__(self, *a, **k):
        super().__init__(*a, directory=self.root, **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        path = Path(self.translate_path(self.path))
        if not m or not path.is_file():
            return super().do_GET()
        size = path.stat().st_size
        start = int(m.group(1))
        end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        if start >= size:
            self.send_error(416)
            return
        self.send_response(206)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            self.wfile.write(f.read(end - start + 1))


def serve(folder):
    handler = type("H", (Ranged,), {"root": str(folder)})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


BEFORE = set()


def strays():
    return [p for p in subprocess.run(["pgrep", "-x", "gaian"], capture_output=True, text=True).stdout.split() if p not in BEFORE]


def stop_all():
    for p in strays():
        try:
            os.kill(int(p), 15)
        except OSError:
            pass
    for _ in range(40):
        if not strays():
            return
        time.sleep(0.5)
    for p in strays():
        try:
            os.kill(int(p), 9)
        except OSError:
            pass


def start(app, profile, port):
    """Start the copy and return a function that runs script in the browser's own scope."""
    subprocess.Popen([str(Path(app) / "gaian"), "--headless", "--no-remote", "--profile", profile, "--remote-debugging-port", str(port), "about:blank"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"})
    ws = None
    end = time.time() + 120          # after an update the program swaps itself in and starts again: allow for that
    while time.time() < end:
        try:
            ws = fc.WS(port)
            break
        except OSError:
            time.sleep(1)
    if not ws:
        raise RuntimeError("the browser didn't come up")
    ws.sock.settimeout(120)
    ws.call("session.new", capabilities={})
    chrome = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]

    def ev(js):
        r = ws.call("script.evaluate", expression=js, target={"context": chrome}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:400])
        return r["result"].get("value")
    return ev


CHECK = """(() => { const { AppUpdater } = ChromeUtils.importESModule("resource://gre/modules/AppUpdater.sys.mjs");
  const names = Object.fromEntries(Object.entries(AppUpdater.STATUS).filter(([, v]) => typeof v === "number").map(([k, v]) => [v, k]));
  const u = globalThis.__gaianUpdate = new AppUpdater(); globalThis.__gaianSeen = [];
  u.addListener((status) => { const n = names[status] || String(status); if (__gaianSeen.at(-1) !== n) __gaianSeen.push(n); });
  u.check(); return true; })()"""


def gaianmira(app):
    """The newer package's built-in companion (start page, inside browser/omni.ja) has the renamed words."""
    return b"Gaianmira" in (app / "browser/omni.ja").read_bytes()


def one_try(old, site, label, expect_new, new_build):
    work = Path(tempfile.mkdtemp(prefix="gaian-update-proof-"))
    try:
        app = work / "gaian"
        shutil.copytree(old, app, symlinks=True)
        (app / "distribution").mkdir(exist_ok=True)
        (app / "distribution/policies.json").write_text(json.dumps({"policies": {
            "AppUpdateURL": f"http://127.0.0.1:{PORT}/{PATH_IN_SITE}/update.xml"}}))
        profile = work / "profile"
        profile.mkdir()
        (profile / "user.js").write_text('user_pref("browser.shell.checkDefaultBrowser", false);\nuser_pref("app.update.log", true);\n'
            # driving the browser from a script makes Firefox switch updates off ("recommended" test settings);
            # a person's browser never has this, so the test copy turns it back on
            'user_pref("remote.prefs.recommended", false);\nuser_pref("app.update.disabledForTesting", false);\n')
        server = serve(site)
        try:
            ev = start(app, str(profile), 9860)
            was = ini(app, "BuildID")
            print(f"  [{label}] starts as package build {was}, maker {ev('Services.appinfo.vendor')!r}, profiles under {ev('Services.dirsvc.get(\"DefProfRt\", Ci.nsIFile).path')}")
            ev(CHECK)
            seen, end = [], time.time() + 420
            while time.time() < end:
                seen = json.loads(ev("JSON.stringify(__gaianSeen)"))
                if seen and seen[-1] in ("READY_FOR_RESTART", "NO_UPDATES_FOUND", "DOWNLOAD_FAILED", "CHECKING_FAILED", "UNSUPPORTED_SYSTEM",
                                         "MANUAL_UPDATE", "INTERNAL_ERROR", "NEVER_CHECKED", "UPDATE_DISABLED_BY_POLICY", "NO_UPDATER", "OTHER_INSTANCE_HANDLING_UPDATES"):
                    break
                time.sleep(1)
            print(f"  [{label}] the updater went through: {' > '.join(seen)}")
            stop_all()
            ev = start(app, str(profile), 9861)
            now = ini(app, "BuildID")
            print(f"  [{label}] after closing and opening: package build {now}, start page says Gaianmira: {gaianmira(app)}")
            stop_all()
            if expect_new:
                return [] if now == new_build else [f"{label}: the older Gaian is build {now} after the update, not {new_build} (steps: {seen})"]
            return [] if now == was else [f"{label}: the older Gaian took an update it should have refused (now build {now})"]
        finally:
            stop_all()
            server.shutdown()
            server.server_close()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    old = Path(sys.argv[1])
    old = old / "gaian" if (old / "gaian" / "application.ini").is_file() else old
    BEFORE.update(subprocess.run(["pgrep", "-x", "gaian"], capture_output=True, text=True).stdout.split())
    old_build, new_build = ini(old, "BuildID"), ini(NEW_APP, "BuildID")
    print(f"  older build {old_build}; newer build {new_build}")
    if not old_build or not new_build or old_build >= new_build:
        sys.exit("The folder given isn't an older build than release/app/gaian.")
    # the real notice points at gaianexchange.com; the test serves the same signed file from this computer
    local = Path(tempfile.mkdtemp(prefix="gaian-update-signed-"))
    try:
        folder = local / PATH_IN_SITE
        folder.mkdir(parents=True)
        mar = next((SITE / PATH_IN_SITE).glob("*.complete.mar"))
        (folder / mar.name).symlink_to(mar.resolve())
        xml = (SITE / PATH_IN_SITE / "update.xml").read_text()
        (folder / "update.xml").write_text(re.sub(r'URL="[^"]*/update/', f'URL="http://127.0.0.1:{PORT}/update/', xml))
        problems = one_try(old, local, "signed update", True, new_build)
    finally:
        shutil.rmtree(local, ignore_errors=True)

    # the same update with its signature taken off: its own checksum is right, so only the signature check can stop it
    bad = Path(tempfile.mkdtemp(prefix="gaian-update-unsigned-"))
    try:
        folder = bad / PATH_IN_SITE
        folder.mkdir(parents=True)
        mar = next((SITE / PATH_IN_SITE).glob("*.complete.mar"))
        env = {**os.environ, "LD_LIBRARY_PATH": str(OBJ / "dist/bin")}
        signmar = next(p for p in (OBJ / "dist/host/bin/signmar", OBJ / "dist/bin/signmar") if p.exists())
        subprocess.run([str(signmar), "-r", str(mar), str(folder / mar.name)], check=True, env=env)
        data = (folder / mar.name).read_bytes()
        xml = (SITE / PATH_IN_SITE / "update.xml").read_text()
        xml = re.sub(r'hashValue="[0-9a-f]+"', f'hashValue="{hashlib.sha512(data).hexdigest()}"', xml)
        xml = re.sub(r'size="\d+"', f'size="{len(data)}"', xml)
        xml = re.sub(r'URL="[^"]*/update/', f'URL="http://127.0.0.1:{PORT}/update/', xml)
        (folder / "update.xml").write_text(xml)
        problems += one_try(old, bad, "update with no signature", False, new_build)
    finally:
        shutil.rmtree(bad, ignore_errors=True)
    print("PROBLEMS:\n  " + "\n  ".join(problems) if problems else "No problems found.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

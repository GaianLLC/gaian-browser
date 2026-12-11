#!/usr/bin/env python3
"""Proves Gaian keeps Gaian Search updated from addons.mozilla.org by itself:
in a throwaway profile (and home folder), Mozilla's older signed 0.5.0
(addons/gaian-search-0.5.0.xpi, from tools/fetch-gaian-search.py 0.5.0)
replaces the copy Gaian installed, then Firefox's own update check runs and
must bring it back to the newest version on addons.mozilla.org.

    python3 tools/store-update-check.py
"""
import importlib.util, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("cs", HERE / "scripts" / "check-settings.py")
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)
OLD = HERE / "addons" / "gaian-search-0.5.0.xpi"
ID = "gaian-search@gaianexchange.com"
newest = json.loads(urllib.request.urlopen(urllib.request.Request(
    "https://addons.mozilla.org/api/v5/addons/addon/gaian-search/",
    headers={"User-Agent": "GaianBuild/1.0"}), timeout=60).read())["current_version"]["version"]

prof = tempfile.mkdtemp(prefix="gaian-update-check-")
Path(prof, "user.js").write_text('user_pref("remote.prefs.recommended", false);\n')
port = 9500 + os.getpid() % 400
proc = subprocess.Popen([str(cs.BIN), "--headless", "--no-remote", "--profile", prof,
                         "--remote-debugging-port", str(port), "about:blank"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                        env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
                             "HOME": tempfile.mkdtemp(prefix="gaian-check-home-")})
problems = []
try:
    for line in proc.stdout:
        if "WebDriver BiDi listening" in line:
            break
    ws = cs.WS(port)
    ws.call("session.new", capabilities={})
    time.sleep(8)
    ctx = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]

    def ev(js):
        r = ws.call("script.evaluate", expression="(async () => {" + js + "})()", target={"context": ctx}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(r["exceptionDetails"]["text"])
        return json.loads(r["result"]["value"])

    AM = 'const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");'
    first = ev(AM + f'const a = await AddonManager.getAddonByID("{ID}"); return JSON.stringify(a ? a.version : null);')
    print(f"  installed by Gaian at start: {first}")
    old = ev(AM + f'''const f = new FileUtils.File({json.dumps(str(OLD))});
        const install = await AddonManager.getInstallForFile(f);
        await install.install();
        const a = await AddonManager.getAddonByID("{ID}");
        return JSON.stringify({{version: a.version, signed: a.signedState, auto: a.applyBackgroundUpdates}});''')
    print(f"  replaced with the older signed copy: {old}")
    if old["version"] != "0.5.0":
        problems.append("couldn't put the older version in place for the test")
    after = ev(AM + f'''const a = await AddonManager.getAddonByID("{ID}");
        const found = await new Promise((done) => a.findUpdates({{
          onUpdateAvailable: (addon, install) => done(install),
          onNoUpdateAvailable: () => done(null),
          onUpdateFinished: () => {{}},
        }}, AddonManager.UPDATE_WHEN_PERIODIC_UPDATE));
        if (!found) return JSON.stringify({{update: null}});
        await found.install();
        const b = await AddonManager.getAddonByID("{ID}");
        return JSON.stringify({{update: found.version, now: b.version, signed: b.signedState}});''')
    print(f"  Firefox's own update check: {after}; newest on addons.mozilla.org: {newest}")
    if after.get("now") != newest:
        problems.append(f"Firefox didn't bring Gaian Search up to {newest}")
finally:
    proc.terminate()
print("PROBLEMS:\n  " + "\n  ".join(problems) if problems else "Gaian Search updates itself from addons.mozilla.org.")
sys.exit(1 if problems else 0)

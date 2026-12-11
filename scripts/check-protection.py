#!/usr/bin/env python3
"""Check that Gaian's built-in uBlock Origin blocks a page from the current
phishing list, and show uBlock's list settings. Throwaway profile, out of sight.

    python3 scripts/check-protection.py https://<a host from the phishing list>/
"""
import base64, importlib.util, json, os, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("cs", HERE / "scripts" / "check-settings.py")
cs = importlib.util.module_from_spec(spec); spec.loader.exec_module(cs)
url = sys.argv[1]
prof = tempfile.mkdtemp(prefix="gaian-prot-")
Path(prof, "user.js").write_text('user_pref("remote.prefs.recommended", false);\n')
port = 9600 + os.getpid() % 300
proc = subprocess.Popen([str(cs.BIN), "--headless", "--no-remote", "--profile", prof, "--window-size=1280,900",
                         "--remote-debugging-port", str(port), "about:blank"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                        env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"})
try:
    for line in proc.stdout:
        if "WebDriver BiDi listening" in line:
            break
    ws = cs.WS(port)
    ws.call("session.new", capabilities={})
    print("Waiting 75 s for uBlock to download its lists on first start...")
    time.sleep(75)
    chrome = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]

    def chrome_eval(js):
        r = ws.call("script.evaluate", expression=js, target={"context": chrome}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:400])
        return r["result"].get("value")

    def open_tab(u):
        chrome_eval(f"""(async () => {{
            const tab = gBrowser.addTab({json.dumps(u)}, {{ triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }});
            gBrowser.selectedTab = tab; return true; }})()""")
        time.sleep(10)
        return chrome_eval("gBrowser.currentURI.spec")

    def shot(name):
        tabs = ws.call("browsingContext.getTree")["contexts"]
        ctx = tabs[-1]["context"]
        r = ws.call("browsingContext.captureScreenshot", context=ctx)
        (HERE / "screenshots" / f"{name}.png").write_bytes(base64.b64decode(r["data"]))

    landed = open_tab(url)
    blocked = "document-blocked.html" in landed
    shot("protection-phishing-test")
    print(("BLOCKED" if blocked else "NOT BLOCKED") + f": {url}\n  Gaian showed: {landed[:110]}")
    host = chrome_eval('WebExtensionPolicy.getByID("uBlock0@raymondhill.net").mozExtensionHostname')
    open_tab(f"moz-extension://{host}/dashboard.html#3p-filters.html")
    time.sleep(3)
    shot("protection-ublock-lists")
    sys.exit(0 if blocked else 1)
finally:
    proc.terminate()

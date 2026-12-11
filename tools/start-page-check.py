#!/usr/bin/env python3
"""Checks Gaian's start and new-tab page in the built browser, hidden, with a
throwaway profile: it is the page made from the website's front page (top-bar
menu, What | Where search bar, Gaian Games card), every picture loads, the
grid button opens "Everything from Gaian", and a search with a place goes to
gaianexchange.com with the words after "#".

    python3 tools/start-page-check.py
"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path.home() / "Projects/owned-business-addon/tools"))
import firefox_check as fc  # noqa: E402

profile = tempfile.mkdtemp(prefix="gaian-start-check-")
Path(profile, "user.js").write_text('user_pref("browser.shell.checkDefaultBrowser", false);\n')
port = 9600 + os.getpid() % 90
proc = subprocess.Popen([os.environ.get("GAIAN_BIN") or str(HERE / "build/obj-gaian/dist/bin/gaian"), "--headless", "--no-remote", "--profile", profile,
                         "--window-size=1280,900", "--remote-debugging-port", str(port), "about:blank"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
                                 # a throwaway home folder: the check must never leave folders in the real one
                                 "HOME": tempfile.mkdtemp(prefix="gaian-check-home-")})
problems = []
try:
    for line in proc.stdout:
        if "WebDriver BiDi listening" in line:
            break
    ws = fc.WS(port)
    ws.sock.settimeout(120)
    ws.call("session.new", capabilities={})
    chrome = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]
    page = ws.call("browsingContext.getTree")["contexts"][0]["context"]

    def ev(js, ctx=None):
        r = ws.call("script.evaluate", expression=js, target={"context": ctx or page}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:500])
        return r["result"].get("value")

    url = None
    for _ in range(40):                                    # the built-in add-on takes a moment to claim the new tab
        url = ev('ChromeUtils.importESModule("resource:///modules/AboutNewTab.sys.mjs").AboutNewTab.newTabURL', chrome)
        if url and url.startswith("moz-extension://"):
            break
        time.sleep(0.5)
    print("  new tab is:", url)
    ws.call("browsingContext.navigate", context=page, url=url, wait="complete")
    time.sleep(1.5)
    got = json.loads(ev("""JSON.stringify({
      parts: { topbar: !!document.getElementById('topbar'), menu: document.querySelectorAll('#apps-panel a').length,
               bar: !!document.querySelector('form.searchbar #q') && !!document.querySelector('form.searchbar #place'),
               games: !!document.querySelector('.games-card'), old_cards: document.querySelectorAll('.newtab-card').length },
      broken: Array.from(document.images).filter(i => !(i.complete && i.naturalWidth > 0)).map(i => i.getAttribute('src')),
      labels: Array.from(document.querySelectorAll('#apps-panel a span:last-child')).map(s => s.textContent),
      relative: Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href')).filter(h => !/^https:\\/\\//.test(h) && h !== 'import/import.html'),
      bring: !!document.querySelector('a[href="import/import.html"]') })"""))
    print("  parts:", got["parts"], "| menu:", got["labels"])
    p = got["parts"]
    if not (p["topbar"] and p["menu"] >= 8 and p["bar"] and p["games"]) or p["old_cards"]:
        problems.append(f"the start page isn't the one made from the website's front page: {p}")
    if got["broken"]:
        problems.append(f"pictures that don't load: {got['broken']}")
    if not got["bring"]:
        problems.append("no 'Bring your bookmarks and passwords' link for people coming from Firefox")
    if got["relative"]:
        problems.append(f"links that don't lead to the website: {got['relative'][:5]}")
    ev("document.getElementById('apps-btn').click(); true")
    if ev("document.getElementById('apps-panel').hidden"):
        problems.append("the grid button doesn't open the menu")
    ev("document.body.click(); true")
    # the "Import bookmarks…" button on the bookmarks toolbar opens Gaian's own Firefox page
    opened = ev("""(async () => {
      let b = document.getElementById("import-button");
      if (!b) {          // a profile only gets the button on its bar after a while: put it there now
        CustomizableUI.addWidgetToArea("import-button", CustomizableUI.AREA_BOOKMARKS);
        b = document.getElementById("import-button");
      }
      if (!b) return "no button";
      b.doCommand();
      for (let i = 0; i < 40; i++) {
        await new Promise(r => setTimeout(r, 250));
        const at = gBrowser.tabs.map(t => t.linkedBrowser.currentURI.spec).find(u => u.endsWith("/import/import.html"));
        if (at) return "opened";
      }
      return "nothing opened: " + gBrowser.tabs.map(t => t.linkedBrowser.currentURI.spec).join(" ").slice(0, 200);
    })()""", chrome)
    print("  the Import bookmarks button:", opened)
    if opened != "opened":
        problems.append(f"the Import bookmarks button doesn't open Gaian's Firefox page: {opened}")
    # ... and that page leads on to the browser's own importer, for other browsers
    tab = next((c["context"] for c in ws.call("browsingContext.getTree")["contexts"] if c["url"].endswith("/import/import.html")), None)
    if tab:
        ev("document.getElementById('others').click(); true", tab)
        other = ev("""(async () => { for (let i = 0; i < 40; i++) { await new Promise(r => setTimeout(r, 250));
          if (gBrowser.tabs.some(t => t.linkedBrowser.currentURI.spec.startsWith("about:preferences"))) return "opened"; } return "nothing opened"; })()""", chrome)
        print("  the importer for other browsers:", other)
        if other != "opened":
            problems.append("the Firefox page's button for other browsers opens nothing")
    ev("""document.getElementById('q').value = 'plumber'; document.getElementById('place').value = 'Houston, TX';
          document.getElementById('form').requestSubmit(); true""")
    time.sleep(4)
    at = ws.call("browsingContext.getTree")["contexts"][0]["url"]
    print("  a search goes to:", at)
    if at != "https://gaianexchange.com/#q=plumber&place=Houston%2C%20TX":
        problems.append(f"a search with a place went to {at}")
finally:
    proc.terminate()
    try:
        proc.wait(20)
    except subprocess.TimeoutExpired:
        proc.kill()
    shutil.rmtree(profile, ignore_errors=True)
print("PROBLEMS:\n  " + "\n  ".join(problems) if problems else "No problems found.")
sys.exit(1 if problems else 0)

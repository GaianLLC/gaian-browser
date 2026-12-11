#!/usr/bin/env python3
"""Checks "Bring your things from Firefox" in the built Gaian browser, hidden,
on THROWAWAY COPIES: a temporary copy of a Firefox profile's bookmark and
password files, and a brand-new Gaian profile. Your real Firefox and Gaian
profiles are only read (the Firefox one), never written.

It prints numbers only: no bookmark, site name or password is ever printed.

    python3 tools/firefox-import-check.py [firefox-profile-folder]
    IMPORT_GAIAN_LIKE=<a Gaian profile folder> python3 tools/firefox-import-check.py     # on a copy of that profile
"""
import configparser, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path.home() / "Projects/owned-business-addon/tools"))
import firefox_check as fc  # noqa: E402

BROWSER = Path(os.environ.get("GAIAN_BIN") or HERE / "build/obj-gaian/dist/bin/gaian")   # GAIAN_BIN: check an unpacked package instead


def firefox_profile():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    for base in (Path.home() / ".config/mozilla/firefox", Path.home() / ".mozilla/firefox"):
        ini = base / "profiles.ini"
        if not ini.is_file():
            continue
        c = configparser.ConfigParser()
        c.read(ini)
        for s in c.sections():
            p = base / c[s].get("Path", "") if c[s].get("Path") else None
            if p and (p / "logins.json").is_file() and (p / "places.sqlite").is_file():
                return p
    sys.exit("No Firefox profile with bookmarks and passwords was found.")


def start(profile, port):
    proc = subprocess.Popen([str(BROWSER), "--headless", "--no-remote", "--profile", profile, "--window-size=1280,900",
                             "--remote-debugging-port", str(port), "about:blank"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"})
    for line in proc.stdout:
        if "WebDriver BiDi listening" in line:
            break
    ws = fc.WS(port)
    ws.sock.settimeout(180)
    ws.call("session.new", capabilities={})
    chrome = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]
    page = ws.call("browsingContext.getTree")["contexts"][0]["context"]

    def ev(js, ctx=None):
        r = ws.call("script.evaluate", expression=js, target={"context": ctx or page}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:500])
        return r["result"].get("value")
    return proc, ws, ev, chrome, page


def stop(proc):
    proc.terminate()
    try:
        proc.wait(30)
    except subprocess.TimeoutExpired:
        proc.kill()


COUNTS = """(async () => {
  const { PlacesUtils } = ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
  const db = await PlacesUtils.promiseDBConnection();
  const marks = (await db.execute("SELECT count(*) AS n FROM moz_bookmarks WHERE type = 1"))[0].getResultByName("n");
  let readable = -1;
  try { readable = (await Services.logins.getAllLogins()).filter(l => l.password && l.password.length).length; } catch (e) {}
  return JSON.stringify({ bookmarks: marks, passwords: await Services.logins.countLoginsAsync("", "", ""), readable });
})()"""


def main():
    src = firefox_profile()
    work = Path(tempfile.mkdtemp(prefix="gaian-import-check-"))
    os.chmod(work, 0o700)
    problems = []
    proc = None
    try:
        # a throwaway copy of the Firefox side: only the files the import reads
        ff = work / "firefox"
        (ff / "prof").mkdir(parents=True)
        for name in ("places.sqlite", "places.sqlite-wal", "logins.json", "key4.db"):
            if (src / name).is_file():
                shutil.copy2(src / name, ff / "prof" / name)
        (ff / "profiles.ini").write_text("[Profile0]\nName=default-release\nIsRelative=1\nPath=prof\n")
        # Firefox also keeps a note of each deleted password (for its sync); those aren't passwords
        want_pw = sum(1 for x in json.loads((src / "logins.json").read_text()).get("logins", []) if not x.get("deleted"))
        gaian = work / "gaian"
        mine = os.environ.get("IMPORT_GAIAN_LIKE")      # a Gaian profile to copy and use instead of a brand-new one
        if mine:
            shutil.copytree(mine, gaian, symlinks=True, ignore=lambda d, names: [n for n in names if n in ("cache2", "lock", ".parentlock", "user.js")
                                                                                  or (n == "chrome" and d.endswith("storage/default"))])
        else:
            gaian.mkdir()
        (gaian / "user.js").write_text('user_pref("browser.shell.checkDefaultBrowser", false);\n'
                                       f'user_pref("extensions.gaian.import.folder", {json.dumps(str(ff))});\n')
        port = 9700 + os.getpid() % 90
        proc, ws, ev, chrome, page = start(str(gaian), port)
        base = None
        for _ in range(40):
            base = ev('ChromeUtils.importESModule("resource:///modules/AboutNewTab.sys.mjs").AboutNewTab.newTabURL', chrome)
            if base and base.startswith("moz-extension://"):
                break
            time.sleep(0.5)
        before = json.loads(ev(COUNTS, chrome))
        print("  a new Gaian profile has:", before)
        ws.call("browsingContext.navigate", context=page, url=base.replace("newtab.html", "import/import.html"), wait="complete")
        card = ""
        for _ in range(60):
            card = ev("(document.querySelector('.import-card .has') || {}).textContent || ''")
            if card:
                break
            time.sleep(0.5)
        print("  the page found:", card or ev("document.getElementById('found').textContent"))
        if " 0 bookmarks" in " " + card:
            print("  browser console:", ev("""(() => { const m = Cc["@mozilla.org/consoleservice;1"].getService(Ci.nsIConsoleService).getMessageArray();
              return JSON.stringify(m.map(x => x.message || String(x)).filter(s => /gaianImport/.test(s)).slice(-3)); })()""", chrome)[:700])
        if not card:
            print("  asked directly:", ev("browser.gaianImport.find().then(r => JSON.stringify(r).replace(/[A-Za-z0-9_.-]+@[^\"]*/g, '…').slice(0, 300), e => 'FAILED ' + e)"))
            errs = ev("""(() => { const m = Cc["@mozilla.org/consoleservice;1"].getService(Ci.nsIConsoleService).getMessageArray();
              return JSON.stringify(m.map(x => x.message || String(x)).filter(s => /gaianImport|import.api|import.js/.test(s)).slice(-4)); })()""", chrome)
            print("  browser console:", errs[:900])
            problems.append("the page found no Firefox profile")
            return report(problems)
        if f"{want_pw} saved password" not in card:
            problems.append(f"the page doesn't show Firefox's {want_pw} saved passwords: {card!r}")

        def press(label, secs=90):
            # the row is marked first: its button may change once pressed
            ev(f"""(() => {{ const b = Array.from(document.querySelectorAll('.import-card button')).find(b => b.textContent === {json.dumps(label)});
                    b.closest('.import-row').dataset.check = {json.dumps(label)}; b.click(); return true; }})()""")
            said = ""
            end = time.time() + secs
            while time.time() < end:
                said = ev(f"document.querySelector('.import-row[data-check={json.dumps(label)}] .said').textContent")
                if said and "Bringing" not in said:
                    break
                time.sleep(0.5)
            return said

        said = press("Bring the bookmarks")
        after = json.loads(ev(COUNTS, chrome))
        print("  bookmarks:", said, "| Gaian now has", after["bookmarks"])
        added = after["bookmarks"] - before["bookmarks"]
        if "Added" not in said or added <= 0:
            problems.append(f"no bookmarks were added: {said!r}")
        said2 = press("Bring the bookmarks")
        again = json.loads(ev(COUNTS, chrome))
        print("  bookmarks, a second time:", said2, "| Gaian now has", again["bookmarks"])
        if again["bookmarks"] != after["bookmarks"]:
            problems.append("bringing the bookmarks twice added some twice")

        said = press("Bring the passwords")
        print("  passwords:", said)
        if f"{want_pw} saved passwords are copied" not in said or "close and open again" not in said:
            problems.append(f"the passwords weren't copied: {said!r}")
        kept = sorted(p.name for p in gaian.glob("*.before-firefox"))
        print("  Gaian's own files kept as:", kept)
        if "key4.db.before-firefox" not in kept:
            problems.append("Gaian's own key file wasn't kept")

        # close and reopen Gaian: are they all there and readable?
        stop(proc)
        proc, ws, ev, chrome, page = start(str(gaian), port + 1)
        time.sleep(3)
        later = json.loads(ev(COUNTS, chrome))
        print("  after closing and reopening Gaian:", later, "| wanted", want_pw, "passwords")
        if later["passwords"] != want_pw or later["readable"] != want_pw:
            problems.append(f"after a restart {later['readable']} of {want_pw} passwords can be read")
        if later["bookmarks"] != after["bookmarks"]:
            problems.append("the bookmarks didn't stay after a restart")
        ws.call("browsingContext.navigate", context=page, url=base.replace("newtab.html", "import/import.html"), wait="complete")
        time.sleep(4)
        rows = ev("Array.from(document.querySelectorAll('.import-row')).map(r => r.textContent).join(' | ')")
        print("  the page now says:", rows[:200])
        if "Bring the passwords" in rows or f"Gaian has {want_pw} saved passwords" not in rows:
            problems.append("after the restart the page still offers to bring the passwords")
        # Firefox's files weren't changed
        for name in ("logins.json", "key4.db"):
            if (ff / "prof" / name).read_bytes() != (src / name).read_bytes():
                problems.append(f"the copy of Firefox's {name} was changed")
    finally:
        if proc:
            stop(proc)
        shutil.rmtree(work, ignore_errors=True)
    return report(problems)


def report(problems):
    print("PROBLEMS:\n  " + "\n  ".join(problems) if problems else "No problems found.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

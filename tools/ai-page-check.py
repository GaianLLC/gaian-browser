#!/usr/bin/env python3
"""Checks Gaian's built-in AI on Gaian Search's page, in the built Gaian
browser, hidden, with a throwaway profile:

1. the model's official address is allowed and other publishers' are not;
2. a question shows the one-time offer and nothing is fetched before a yes;
3. after "Download Gaian's AI" the answer appears, with the note;
4. a certification question gets Gaian Search's own meaning (DBE);
5. an ordinary search shows no box;
6. "Turn off" hides it and offers to turn it back on; "Remove" takes the model away.

The model is served from this computer (models/), so the check downloads
nothing from outside; MOZ_ALLOW_EXTERNAL_ML_HUB and the pref
extensions.gaian.ai.hub are test switches for that. The search page is the
live one on gaianexchange.com.

    python3 tools/ai-page-check.py [picture-folder]
"""
import base64
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path.home() / "Projects/owned-business-addon/tools"))
import firefox_check as fc  # noqa: E402

BROWSER = Path(os.environ.get("GAIAN_BIN") or HERE / "build/obj-gaian/dist/bin/gaian")   # GAIAN_BIN: check an unpacked package instead
MODELS = HERE / "models"
SITE = "https://gaianexchange.com/gaian-search/"
HUB_PORT = 8778
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
fetched = []


class Hub(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(MODELS), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        fetched.append(self.path)
        super().do_GET()

    def do_HEAD(self):
        fetched.append("HEAD " + self.path.replace(".gguf", ".head"))
        super().do_HEAD()


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", HUB_PORT), Hub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # CHECK_PROFILE_COPY: a copy of an existing profile, to check that a profile made before
    # the AI parts existed picks them up (only the offer is checked, and nothing is downloaded)
    old = os.environ.get("CHECK_PROFILE_COPY")
    # CHECK_REAL=1: no stand-in. The browser fetches the model from its real source (2.5 GB),
    # with no test switches, and the check stops after the first answer.
    real = os.environ.get("CHECK_REAL") == "1"
    profile = old or tempfile.mkdtemp(prefix="gaian-ai-check-")
    Path(profile, "user.js").write_text(
        'user_pref("browser.shell.checkDefaultBrowser", false);\n'
        + ("" if real else f'user_pref("extensions.gaian.ai.hub", "http://127.0.0.1:{HUB_PORT}/");\n')
        )      # the engine's own storage limit is left as the browser ships it (4 GiB): Gaian's AI must cope
    port = 9900 + os.getpid() % 90
    env = {**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"}
    if not real:
        env["MOZ_ALLOW_EXTERNAL_ML_HUB"] = "1"
    proc = subprocess.Popen([str(BROWSER), "--headless", "--no-remote", "--profile", profile, "--window-size=1280,1000",
                             "--remote-debugging-port", str(port), "about:blank"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    problems = []
    log = []
    try:
        for line in proc.stdout:
            log.append(line)
            if "WebDriver BiDi listening" in line:
                break
        threading.Thread(target=lambda: [log.append(x) for x in proc.stdout], daemon=True).start()
        ws = fc.WS(port)
        ws.sock.settimeout(300)
        ws.call("session.new", capabilities={})
        chrome = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]
        page = ws.call("browsingContext.getTree")["contexts"][0]["context"]

        def ev(js, ctx=None):
            r = ws.call("script.evaluate", expression=js, target={"context": ctx or page}, awaitPromise=True)
            if r.get("type") == "exception":
                raise RuntimeError(json.dumps(r["exceptionDetails"])[:900])
            return r["result"].get("value")

        def box():
            return json.loads(ev("""(() => { const b = document.getElementById('gaian-ai-answer');
              return JSON.stringify(b ? {hidden: b.hidden, why: b.dataset.ai || '', text: (b.querySelector('.ai-text') || {}).textContent || '',
                line: (b.querySelector('.ai-line') || {}).textContent || '', note: (b.querySelector('.ai-note') || {}).textContent || '',
                buttons: Array.from(b.querySelectorAll('button')).map(x => x.textContent)} : {missing: true}); })()"""))

        def wait_for(test, secs=60):
            end = time.time() + secs
            b = {}
            while time.time() < end:
                b = box()
                if test(b):
                    return b
                time.sleep(0.5)
            return b

        def press(label):
            ev(f"Array.from(document.querySelectorAll('#gaian-ai-answer button')).find(x => x.textContent === {json.dumps(label)}).click(); true")

        def shot(name):
            if SHOTS:
                ev("window.scrollTo(0, 0); true")
                time.sleep(0.6)
                png = ws.call("browsingContext.captureScreenshot", context=page)["data"]
                (SHOTS / name).write_bytes(base64.b64decode(png))

        def go(q):
            ws.call("browsingContext.navigate", context=page, url=SITE + "#q=" + q.replace(" ", "%20"), wait="complete")
            ev("location.reload(); true")
            time.sleep(2.5)

        # 1. The allowed addresses, as the engine itself judges them (no env switch involved here)
        allowed = json.loads(ev("""(async () => {
          const { MLEngineParent } = ChromeUtils.importESModule("resource://gre/actors/MLEngineParent.sys.mjs");
          const { URLChecker } = ChromeUtils.importESModule("chrome://global/content/ml/Utils.sys.mjs");
          const c = new URLChecker(await MLEngineParent.getAllowDenyList());
          const ok = (u) => { const r = c.allowedURL(u); return typeof r === "object" ? !!r.allowed : !!r; };
          return JSON.stringify({ qwen: ok("https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf"),
                                  other: ok("https://huggingface.co/someone-else/some-model/resolve/main/x.gguf"),
                                  elsewhere: ok("https://example.com/Qwen/x.gguf") });
        })()""", chrome))
        print("  allowed addresses:", allowed)
        if not allowed["qwen"] or allowed["other"] or allowed["elsewhere"]:
            problems.append(f"the model address rules are wrong: {allowed}")

        # 2. A question, asked the way the browser itself sends a search (its own default search
        #    engine's address for these words, not an address written here): the offer, and nothing fetched yet
        own = ev("""(async () => { const { SearchService } = ChromeUtils.importESModule("moz-src:///toolkit/components/search/SearchService.sys.mjs");
          await SearchService.init(); const e = await SearchService.getDefault();
          return e.name + " | " + e.getSubmission("what is a DBE certification").uri.spec; })()""", chrome)
        print("  the browser's own search:", own)
        ws.call("browsingContext.navigate", context=page, url=own.split(" | ", 1)[1], wait="complete")
        ws.call("browsingContext.reload", context=page, wait="complete")
        time.sleep(2.5)
        b = wait_for(lambda b: not b.get("missing") and not b.get("hidden"), 30)
        print("  first question:", {k: (v[:110] if isinstance(v, str) else v) for k, v in b.items()})
        if b.get("missing"):
            problems.append("the answer box isn't on the page (the page script didn't run)")
            return report(problems, log)
        if "Download Gaian's AI" not in b.get("buttons", []):
            problems.append(f"no download offer: {b}")
            return report(problems, log)
        if any(".gguf" in p for p in fetched):
            problems.append("the model was fetched before the person said yes")
        shot("ai-offer.png")
        if old and not real:
            return report(problems, log)

        # 3 + 4. Yes: download, then the answer with Gaian Search's own meaning
        press("Download Gaian's AI")
        seen = set()
        end = time.time() + 240
        while time.time() < end:
            b = box()
            if b.get("line"):
                seen.add(b["line"].split("…")[0])
            if b.get("text") and "Download" not in " ".join(b.get("buttons", [])):
                break
            time.sleep(0.5)
        print("  on the way:", sorted(seen))
        print("  answer:", b.get("text", "")[:300])
        print("  note:", b.get("note", "")[:200], "| buttons:", b.get("buttons"))
        said = b.get("text", "").lower()
        if "disadvantaged" not in said or "transportation" not in said or "diesel" in said:
            problems.append("the DBE answer doesn't give Gaian Search's meaning")
        if "It can be wrong" not in b.get("note", "") or "not from the web" not in b.get("note", ""):
            problems.append("the answer has no warning note")
        if real:
            if any(".gguf" in p for p in fetched):
                problems.append("the stand-in was used although this was the real run")
            return report(problems, log)
        if not any(".gguf" in p for p in fetched):
            problems.append("the model wasn't fetched from the stand-in address")
        shot("ai-answer.png")

        # a second question, now that the model is here: straight to the answer
        go("how does a heat pump work")
        t0 = time.time()
        b = wait_for(lambda b: bool(b.get("text")) and "Download" not in " ".join(b.get("buttons", [])), 90)
        print(f"  second question ({time.time() - t0:.0f}s):", b.get("text", "")[:160] or b)
        if not b.get("text"):
            problems.append(f"no answer to the second question: {b}")

        # other ways of asking are questions too; one about something that changes gets the set reply, not the model
        go("how many ounces in a pound")
        b = wait_for(lambda b: bool(b.get("text")) and "Download" not in " ".join(b.get("buttons", [])), 90)
        print("  how many ounces in a pound:", b.get("text", "")[:120] or b)
        if "16" not in b.get("text", ""):
            problems.append(f"no answer to a 'how many' question: {b}")
        go("who won the world series last year")
        b = wait_for(lambda b: bool(b.get("text")) and "Download" not in " ".join(b.get("buttons", [])), 60)
        print("  who won the world series last year:", b.get("text", "")[:90], "|", b.get("note", "")[:60])
        if "can't answer this one" not in b.get("text", "") or "set reply" not in b.get("note", ""):
            problems.append(f"a question about a recent event reached the model: {b}")

        # on a wide window the page's Wikipedia answer is a panel on the right: the AI box stays in the
        # left column, clear of it, and the panel starts level with the row under the search bar
        ws.call("browsingContext.setViewport", context=page, viewport={"width": 1880, "height": 1000})
        ev("localStorage.setItem('gaian.web', 'on'); true")          # "Also search the web", which brings the Wikipedia answer
        go("how does a heat pump work")
        b = wait_for(lambda b: bool(b.get("text")) and "Download" not in " ".join(b.get("buttons", [])), 90)
        print("  with the web on:", b.get("note", "")[:150])
        if "Wikipedia's article “Heat pump”" not in b.get("note", ""):       # the AI was handed the page's Wikipedia opening
            problems.append(f"the AI wasn't given the Wikipedia opening the page shows: {b.get('note')}")
        for _ in range(40):
            if ev("!document.getElementById('web-answer').hidden"):
                break
            time.sleep(0.5)
        time.sleep(2)
        lay = json.loads(ev("""JSON.stringify((() => { const g = (s) => { const e = document.querySelector(s); if (!e || e.hidden) return null;
            const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]; };
          return { ai: g('#gaian-ai-answer'), wiki: g('#web-answer'), row: g('.owner-filter'), switches: g('.switches'), results: g('#businesses') }; })())"""))
        print("  wide window:", lay)
        if not lay["wiki"]:
            print("  (no Wikipedia panel on the page for this question, so the side-by-side layout wasn't checked)")
        elif not lay["ai"] or lay["ai"][2] > lay["wiki"][0] or abs(lay["wiki"][1] - lay["row"][1]) > 12 or lay["ai"][1] < lay["switches"][3] \
                or (lay["results"] and lay["ai"][3] > lay["results"][1]):
            problems.append(f"the AI box and the Wikipedia panel don't sit side by side on a wide window: {lay}")
        shot("ai-with-panel.png")
        ev("localStorage.removeItem('gaian.web'); true")
        ws.call("browsingContext.setViewport", context=page, viewport={"width": 1280, "height": 1000})

        # the address the browser's own search sends people to: the site's front address, with + for spaces
        # (settings/search-config-v2.json). The AI must answer there too, and on no other page of the site.
        ws.call("browsingContext.navigate", context=page, url="https://gaianexchange.com/#q=what+is+a+HUBZone%3F", wait="complete")
        ws.call("browsingContext.reload", context=page, wait="complete")
        b = wait_for(lambda b: bool(b.get("text")) and "Download" not in " ".join(b.get("buttons", [])), 90)
        print("  from the browser's own search address:", b.get("text", "")[:100] or b)
        if "Small Business Administration" not in b.get("text", ""):
            problems.append(f"no AI answer at the address the browser's own search uses (gaianexchange.com/#q=...): {b}")
        ws.call("browsingContext.navigate", context=page, url="https://gaianexchange.com/games/#q=what+is+a+HUBZone%3F", wait="complete")
        time.sleep(3)
        if not box().get("missing"):
            problems.append("the AI box is on another page of the site (gaianexchange.com/games/)")

        # 5. An ordinary search: no box
        go("plumber")
        time.sleep(2)
        b = box()
        print("  ordinary search: box hidden:", b.get("hidden"))
        if not b.get("hidden"):
            problems.append("a box on an ordinary search")

        # 6. Turn off, turn on, remove
        go("what is osmosis")
        b = wait_for(lambda b: bool(b.get("text")) and "Turn off Gaian's AI" in b.get("buttons", []), 90)
        if "Turn off Gaian's AI" not in b.get("buttons", []):
            problems.append(f"no answer to the third question: {b}")
            return report(problems, log)
        press("Turn off Gaian's AI")
        time.sleep(1)
        go("what is a tide")
        b = wait_for(lambda b: not b.get("hidden"), 15)
        print("  after turning off:", b.get("line"), b.get("buttons"))
        if "off" not in b.get("line", "") or "Turn it on" not in b.get("buttons", []):
            problems.append(f"turning off didn't stick: {b}")
        else:
            press("Turn it on")
            b = wait_for(lambda b: bool(b.get("text")), 90)
            if not b.get("text"):
                problems.append("turning it back on gave no answer")
            else:
                press("Remove it from this computer")
                b = wait_for(lambda b: "removed" in b.get("line", "") or "couldn't" in b.get("line", ""), 60)
                print("  remove:", b.get("line"))
                here = ev("""(async () => { const { ModelHub } = ChromeUtils.importESModule("chrome://global/content/ml/ModelHub.sys.mjs");
                  const l = await new ModelHub().listModels(); return JSON.stringify(l); })()""", chrome)
                print("  models left in the browser:", here[:200])
                if "removed" not in b.get("line", "") or "Qwen" in here:
                    problems.append("the model wasn't removed")
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill()
        server.shutdown()
        if not os.environ.get("CHECK_PROFILE_COPY"):      # a folder this check didn't make is never removed by it
            shutil.rmtree(profile, ignore_errors=True)
    return report(problems, log)


def report(problems, log):
    if problems:
        errs = [x.strip()[:300] for x in log if "gaianAI" in x or "JavaScript error" in x][-8:]
        print("PROBLEMS:\n  " + "\n  ".join(problems))
        if errs:
            print("--- from the browser's log ---\n  " + "\n  ".join(errs))
        return 1
    print("No problems found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

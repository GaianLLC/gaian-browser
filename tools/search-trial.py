#!/usr/bin/env python3
"""A trial of the whole search as a visitor in the Gaian browser gets it:
asks a list of searches on the live Gaian Search page, hidden, with a
throwaway profile, "Also search the web" on and Gaian's AI on, and writes down
for each what came back: the AI's answer, the Wikipedia panel, the business
count and first businesses, the web count and first web results, and how long
each part took.

The AI's model is served from this computer (models/), as in ai-page-check.py,
so nothing large is downloaded. The searches themselves go where a visitor's
would: the live page, Mwmbl and Wikipedia.

    python3 tools/search-trial.py searches.txt out.json

searches.txt: one search per line, "words" or "words | place"; # starts a note.
"""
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

BROWSER = HERE / "build/obj-gaian/dist/bin/gaian"
MODELS = HERE / "models"
SITE = "https://gaianexchange.com/gaian-search/"
HUB_PORT = 8779
PER_SEARCH = 80            # seconds at most for one search

READ = """(() => { const T = (e) => e ? e.textContent.replace(/\\s+/g, ' ').trim() : '';
  const vis = (id) => { const e = document.getElementById(id); return !!e && !e.hidden; };
  const ai = document.getElementById('gaian-ai-answer');
  return JSON.stringify({
    biz: vis('businesses') ? T(document.getElementById('biz-summary')) : null,
    bizTop: vis('businesses') ? Array.from(document.querySelectorAll('#biz-results > li')).slice(0, 5).map(li => T(li).slice(0, 230)) : [],
    nearby: vis('nearby') ? T(document.getElementById('nearby')).slice(0, 220) : null,
    elsewhere: vis('elsewhere') ? T(document.getElementById('elsewhere')).slice(0, 320) : null,
    web: vis('web-section') ? T(document.getElementById('web-summary')) : null,
    webTop: vis('web-section') ? Array.from(document.querySelectorAll('#web-results > li')).slice(0, 6).map(li => ({
      t: T(li.querySelector('a, .web-title')).slice(0, 110), u: T(li.querySelector('.web-url')).slice(0, 80), s: T(li.querySelector('.web-snippet')).slice(0, 150) })) : [],
    wiki: vis('web-answer') ? { title: T(document.querySelector('.web-answer-title')), about: T(document.querySelector('.web-answer-about')),
      text: T(document.querySelector('.web-answer-text')).slice(0, 280), pic: !!document.querySelector('.web-answer-pic') } : null,
    ai: ai && !ai.hidden ? { text: T(ai.querySelector('.ai-text')), line: T(ai.querySelector('.ai-line')), note: T(ai.querySelector('.ai-note')),
      buttons: Array.from(ai.querySelectorAll('button')).map(b => b.textContent) } : null,
    aiWhy: ai ? (ai.dataset.ai || '') : 'no box',
    mean: T(document.querySelector('.did-you-mean')) }); })()"""


class Hub(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(MODELS), **k)

    def log_message(self, *a):
        pass


def main():
    searches = []
    for line in Path(sys.argv[1]).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            q, _, place = line.partition("|")
            searches.append((q.strip(), place.strip()))
    out_path = Path(sys.argv[2])

    server = http.server.ThreadingHTTPServer(("127.0.0.1", HUB_PORT), Hub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="gaian-search-trial-")
    Path(profile, "user.js").write_text(
        'user_pref("browser.shell.checkDefaultBrowser", false);\n'
        f'user_pref("extensions.gaian.ai.hub", "http://127.0.0.1:{HUB_PORT}/");\n')
    port = 9800 + os.getpid() % 90
    env = {**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1", "MOZ_ALLOW_EXTERNAL_ML_HUB": "1"}
    proc = subprocess.Popen([str(BROWSER), "--headless", "--no-remote", "--profile", profile, "--window-size=1880,1000",
                             "--remote-debugging-port", str(port), "about:blank"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    rows = []
    try:
        for line in proc.stdout:
            if "WebDriver BiDi listening" in line:
                break
        threading.Thread(target=lambda: [None for _ in proc.stdout], daemon=True).start()
        ws = fc.WS(port)
        ws.sock.settimeout(300)
        ws.call("session.new", capabilities={})
        page = ws.call("browsingContext.getTree")["contexts"][0]["context"]
        ws.call("browsingContext.setViewport", context=page, viewport={"width": 1880, "height": 1000})

        def ev(js):
            r = ws.call("script.evaluate", expression=js, target={"context": page}, awaitPromise=True)
            if r.get("type") == "exception":
                raise RuntimeError(json.dumps(r["exceptionDetails"])[:600])
            return r["result"].get("value")

        ws.call("browsingContext.navigate", context=page, url=SITE + "#", wait="complete")
        ev("localStorage.setItem('gaian.web', 'on'); localStorage.setItem('gaian.self', 'on'); true")

        pause = float(os.environ.get("TRIAL_PAUSE", "0"))     # seconds to rest between searches (Wikipedia refuses bursts from one address)
        for q, place in searches:
            time.sleep(pause)
            url = SITE + "#q=" + q.replace("%", "%25").replace(" ", "%20").replace("?", "%3F").replace("&", "%26") \
                + ("&place=" + place.replace(" ", "%20").replace(",", "%2C") if place else "")
            ws.call("browsingContext.navigate", context=page, url=url, wait="complete")
            ws.call("browsingContext.reload", context=page, wait="complete")     # wait for the fresh page, or the old one gets read
            t0 = time.time()
            took = {}
            time.sleep(1.5)
            r = {}
            while time.time() - t0 < PER_SEARCH:
                try:
                    r = json.loads(ev(READ))
                except Exception:
                    time.sleep(0.5)
                    continue
                now = round(time.time() - t0, 1)
                biz_done = r["biz"] is not None and not any(x in r["biz"] for x in ("Searching", "Loading", "Still loading", "so far"))
                web_done = (r["web"] is not None and "Searching" not in r["web"]) or (r["web"] is None and now > 12)
                a = r["ai"]
                if a and "Download Gaian's AI" in a["buttons"]:          # the one-time yes
                    ev("Array.from(document.querySelectorAll('#gaian-ai-answer button')).find(x => x.textContent === \"Download Gaian's AI\").click(); true")
                    time.sleep(1)
                    continue
                ai_done = (a is None and now > 4) or bool(a and a["text"] and "Turn off Gaian's AI" in a["buttons"]) \
                    or bool(a and ("Try again" in a["buttons"] or "Turn it on" in a["buttons"]))
                if biz_done:
                    took.setdefault("businesses", now)
                if web_done:
                    took.setdefault("web", now)
                if ai_done and a:
                    took.setdefault("ai", now)
                if r["wiki"]:
                    took.setdefault("wikipedia", now)
                if biz_done and web_done and ai_done:
                    break
                time.sleep(0.5)
            r.update({"q": q, "place": place, "seconds": took, "gave_up": time.time() - t0 >= PER_SEARCH})
            rows.append(r)
            print(f"[{len(rows)}/{len(searches)}] {q}{' | ' + place if place else ''}: {took}{' GAVE UP' if r['gave_up'] else ''}", flush=True)
            out_path.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill()
        server.shutdown()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

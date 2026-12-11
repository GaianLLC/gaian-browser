#!/usr/bin/env python3
"""Start Gaian out of sight with a brand-new profile and read back, from inside
the running browser, the actual value of every setting Gaian changes.
Prints a checklist; exits 1 if anything is not as intended.

Uses Firefox's built-in remote control (WebDriver BiDi) in a throwaway profile.
"""
import base64, json, os, socket, struct, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BIN = Path(os.environ.get("GAIAN_BIN") or HERE / "build" / "obj-gaian" / "dist" / "bin" / "gaian")   # GAIAN_BIN: check an unpacked package instead

EXPECT = [  # (what it means, preference, expected value)
    ("Telemetry upload off", "datareporting.healthreport.uploadEnabled", False),
    ("Telemetry off", "toolkit.telemetry.enabled", False),
    ("Studies off", "app.shield.optoutstudies.enabled", False),
    ("No remote feature rollouts", "nimbus.rollouts.enabled", False),
    ("Remote experiments off", "app.normandy.enabled", False),
    ("Sponsored shortcuts off", "browser.newtabpage.activity-stream.showSponsoredTopSites", False),
    ("Sponsored stories off", "browser.newtabpage.activity-stream.showSponsored", False),
    ("Story feed off", "browser.newtabpage.activity-stream.discoverystream.enabled", False),
    ("Sponsored address-bar suggestions off", "browser.urlbar.suggest.quicksuggest.sponsored", False),
    ("Search suggestions off", "browser.search.suggest.enabled", False),
    ("No DNS prefetch", "network.dns.disablePrefetch", True),
    ("No link prefetch", "network.prefetch-next", False),
    ("No warm-up connections", "network.http.speculative-parallel-limit", 0),
    ("No connectivity checks", "network.connectivity-service.enabled", False),
    ("No captive-portal checks", "network.captive-portal-service.enabled", False),
    ("No region lookups", "browser.region.update.enabled", False),
    ("Encrypted DNS not sent to a third party", "network.trr.mode", 5),
    ("HTTPS-only mode", "dom.security.https_only_mode", True),
    ("Strict tracking protection", "browser.contentblocking.category", "strict"),
    ("Global Privacy Control signal", "privacy.globalprivacycontrol.enabled", True),
    ("Google video plugin (DRM) off", "media.eme.enabled", False),
    ("Google video plugin not fetched", "media.gmp-widevinecdm.enabled", False),
    ("Mozilla account and sync off", "identity.fxaccounts.enabled", False),
    ("No remote updates to built-in add-ons", "extensions.systemAddon.update.enabled", False),
    ("No add-on recommendations", "browser.discovery.enabled", False),
    ("Cloud AI chatbot off", "browser.ml.chat.enabled", False),
]


class WS:
    def __init__(self, port):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /session HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        self.buf, self.n = buf.split(b"\r\n\r\n", 1)[1], 0

    def _read(self, n):
        while len(self.buf) < n:
            self.buf += self.s.recv(1 << 20)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self):
        data = b""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            n = struct.unpack(">H", self._read(2))[0] if n == 126 else struct.unpack(">Q", self._read(8))[0] if n == 127 else n
            data += self._read(n)
            if b1 & 0x80:
                return json.loads(data)

    def call(self, method, **params):
        self.n += 1
        p = json.dumps({"id": self.n, "method": method, "params": params}).encode()
        h = bytes([0x81]) + (bytes([0x80 | len(p)]) if len(p) < 126 else bytes([0x80 | 126]) + struct.pack(">H", len(p)))
        m = os.urandom(4)
        self.s.sendall(h + m + bytes(b ^ m[i % 4] for i, b in enumerate(p)))
        while True:
            msg = self.recv()
            if msg.get("id") == self.n:
                if msg.get("type") == "error":
                    raise RuntimeError(f"{method}: {msg.get('message')}")
                return msg.get("result", {})


def main():
    prof = tempfile.mkdtemp(prefix="gaian-check-")
    # Firefox's remote control normally applies "recommended" automation settings,
    # which switch tracking protection off. Turn that off so the checklist sees
    # Gaian exactly as a person would.
    Path(prof, "user.js").write_text('user_pref("remote.prefs.recommended", false);\n')
    port = 9500 + os.getpid() % 400
    proc = subprocess.Popen([str(BIN), "--headless", "--no-remote", "--profile", prof,
                             "--remote-debugging-port", str(port), "about:blank"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            env={**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
                                 # a throwaway home folder: the check must never leave folders in the real one
                                 "HOME": tempfile.mkdtemp(prefix="gaian-check-home-")})
    try:
        for line in proc.stdout:
            if "WebDriver BiDi listening" in line:
                break
        ws = WS(port)
        ws.call("session.new", capabilities={})
        time.sleep(8)   # let the search service settle and bundled add-ons install
        ctx = ws.call("browsingContext.getTree", **{"moz:scope": "chrome"})["contexts"][0]["context"]
        prefs = [p for _, p, _ in EXPECT]
        js = """(async () => {
            const out = {};
            for (const p of %s) {
              const t = Services.prefs.getPrefType(p);
              out[p] = t === 128 ? Services.prefs.getBoolPref(p) : t === 64 ? Services.prefs.getIntPref(p)
                     : t === 32 ? Services.prefs.getStringPref(p) : null;
            }
            const { SearchService } = ChromeUtils.importESModule(
              "moz-src:///toolkit/components/search/SearchService.sys.mjs");
            await SearchService.init();
            out.__default = (await SearchService.getDefault()).name;
            out.__engines = (await SearchService.getVisibleEngines()).map(e => e.name);
            out.__policies = Services.policies.status;
            const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
            const ubo = await AddonManager.getAddonByID("uBlock0@raymondhill.net");
            const gs = await AddonManager.getAddonByID("gaian-search@gaianexchange.com");
            out.__gs = gs ? { version: gs.version, active: gs.isActive, builtin: gs.isBuiltin, signed: gs.signedState,
                              autoUpdate: gs.applyBackgroundUpdates, location: gs.location?.name ?? null } : null;
            const gb = await AddonManager.getAddonByID("gaian-browser@gaianexchange.com");
            out.__gb = gb ? { version: gb.version, active: gb.isActive, builtin: gb.isBuiltin } : null;
            const eng = await SearchService.getDefault();
            out.__gsurl = eng.getSubmission("test words").uri.spec;
            out.__gsicon = !!(await eng.getIconURL(32));
            const { ExperimentAPI } = ChromeUtils.importESModule("resource://nimbus/ExperimentAPI.sys.mjs");
            out.__nimbus = ExperimentAPI.enabled;
            const { AboutNewTab } = ChromeUtils.importESModule("resource:///modules/AboutNewTab.sys.mjs");
            const { HomePage } = ChromeUtils.importESModule("resource:///modules/HomePage.sys.mjs");
            out.__newtab = AboutNewTab.newTabURL;
            out.__home = HomePage.get();
            out.__gsbase = gb ? gb.getResourceURI("").spec : null;
            out.__ubo = ubo ? { version: ubo.version, active: ubo.isActive, signed: ubo.signedState } : null;
            const { DoHConfigController } = ChromeUtils.importESModule("moz-src:///toolkit/components/doh/DoHConfig.sys.mjs");
            // The settings page reads this same list (privacy.js); the pref wins over Mozilla's remote list
            const cfg = DoHConfigController.currentConfig;
            out.__doh = cfg ? cfg.providerList.map(p => p.uri)
                            : JSON.parse(Services.prefs.getStringPref("doh-rollout.provider-list", "[]")).map(p => p.uri);
            return JSON.stringify(out);
        })()""" % json.dumps(prefs)
        r = ws.call("script.evaluate", expression=js, target={"context": ctx}, awaitPromise=True)
        if r.get("type") == "exception":
            raise RuntimeError(json.dumps(r.get("exceptionDetails"))[:800])
        got = json.loads(r["result"]["value"])
        # Picture of the new-tab page, as a person would see it
        if got.get("__newtab", "").startswith("moz-extension://"):
            tab = ws.call("browsingContext.create", type="tab")["context"]
            ws.call("browsingContext.setViewport", context=tab, viewport={"width": 1280, "height": 800})
            ws.call("browsingContext.navigate", context=tab, url=got["__newtab"], wait="complete")
            time.sleep(1.5)
            shot = ws.call("browsingContext.captureScreenshot", context=tab)["data"]
            Path(HERE, "screenshots").mkdir(exist_ok=True)
            Path(HERE, "screenshots", "new-tab.png").write_bytes(__import__("base64").b64decode(shot))
    finally:
        proc.terminate()
        proc.wait(timeout=20)
    bad = 0
    for label, pref, want in EXPECT:
        ok = got.get(pref) == want
        bad += not ok
        print(f"{'OK ' if ok else 'NO '} {label}  ({pref} = {got.get(pref)!r})")
    ok = got["__default"] == "Gaian Search"
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Default search is Gaian Search  (default = {got['__default']!r})")
    ok = not any("google" in e.lower() for e in got["__engines"])
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} No Google search engine  (engines: {', '.join(got['__engines'])})")
    ok = got["__policies"] != 1
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} No policy file in use, so no 'managed by your organization'  (status {got['__policies']})")
    g = got.get("__gs")
    ok = bool(g and g["active"] and not g["builtin"] and g.get("signed", 0) > 0 and g.get("autoUpdate") != 0)
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Gaian Search installed from Mozilla's signed copy, on, and updated by Firefox  ({g})")
    gb = got.get("__gb")
    ok = bool(gb and gb["active"] and gb["builtin"])
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Gaian companion (start page, AI, import) built in and on  ({gb})")
    ok = got.get("__gsurl") == "https://gaianexchange.com/#q=test%20words"
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Searches go to the site with the words after #  ({got.get('__gsurl')})")
    ok = got.get("__gsicon") is True
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Gaian Search shows its logo in the search menus  ({got.get('__gsicon')})")
    ok = got.get("__nimbus") is False
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Mozilla's experiment system fully off, so its list isn't downloaded  (on = {got.get('__nimbus')})")
    nt, hp = got.get("__newtab", ""), got.get("__home", "")
    ok = nt.startswith("moz-extension://") and nt.endswith("/newtab.html")
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} New tab is Gaian's starfield page  ({nt})")
    ok = hp.startswith("moz-extension://") and hp.endswith("/newtab.html")
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Home page is Gaian's starfield page  ({hp})")
    u = got.get("__ubo")
    ok = bool(u and u["active"] and u["signed"] and u["signed"] > 0)
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} uBlock Origin installed, on and signed by Mozilla  ({u})")
    ok = got.get("__doh") == ["https://dns.quad9.net/dns-query"]
    bad += not ok
    print(f"{'OK ' if ok else 'NO '} Quad9 is the secure-lookup provider offered  ({got.get('__doh')})")
    print(f"\n{len(EXPECT) + 11 - bad} of {len(EXPECT) + 11} as intended")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

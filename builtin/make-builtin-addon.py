#!/usr/bin/env python3
"""Make Gaian's built-in companion add-on ("Gaian", gaian-browser@gaianexchange.com)
in Gaian's source: the parts only a browser's own add-on may have, which change
rarely and travel with the browser's updates:
  * the starfield start and new-tab page (made from the website's front page),
  * the built-in AI answers on Gaian Search's page (ai/, browser.gaianAI),
  * "Bring your things from Firefox" (import/, browser.gaianImport),
  * the "gs" address-bar keyword, which opens Gaian Search with your words.
Gaian Search itself is NOT built in any more (2026-12-11): the browser installs
Mozilla's signed copy on first start (scripts/install-settings.sh puts it in
distribution/extensions/), so Firefox keeps it updated from addons.mozilla.org
like any add-on, and a new Gaian Search never needs a new browser.
(The folder keeps the name gaian-search so the build files and patch 0004 stay as they are.)"""
import json, shutil, sys, time
from pathlib import Path
src = Path.home() / "Projects/owned-business-addon/addon"
dest = Path(sys.argv[1]) / "browser/extensions/gaian-search"
here = Path(__file__).resolve().parent / "gaian-search"
if dest.exists():
    shutil.rmtree(dest)
ext = dest / "extension"
ext.mkdir(parents=True)
for name in ("jar.mn", "moz.build"):
    shutil.copy2(here / name, dest / name)
# From the add-on project: the look (style sheet, fonts, pictures) and shared.js,
# for its "Ask Gaianmira" helpers (canAskGravity, askGravity)
for name in ("style.css", "shared.js"):
    shutil.copy2(src / name, ext / name)
for folder in ("fonts", "images"):
    shutil.copytree(src / folder, ext / folder)
shutil.copytree(here / "ai", ext / "ai")
shutil.copytree(here / "import", ext / "import")
shutil.copy2(here / "companion.js", ext / "companion.js")
m = {
    "manifest_version": 3,
    "name": "Gaian",
    "description": "Gaian's start page, built-in AI answers and \u201cBring your things from Firefox\u201d.",
    # A fourth number that rises with every build, so a profile that already has
    # it takes the new copy (a built-in add-on is refreshed only when its version changes)
    "version": "1.0." + time.strftime("%y%m%d%H%M")[1:],
    "browser_specific_settings": {"gecko": {"id": "gaian-browser@gaianexchange.com"}},
    "icons": {"48": "images/gaian-logo.png", "96": "images/gaian-logo.png"},
    "background": {"scripts": ["companion.js", "ai/ai-background.js"]},
    # nativeMessaging: the start page's "Ask Gaianmira instead" (Gaianmira is a program on this
    # same computer; nothing leaves it). storage: the AI's two choices (aiYes, aiOff).
    "permissions": ["storage", "nativeMessaging"],
    "host_permissions": ["https://gaianexchange.com/*"],
    "chrome_url_overrides": {"newtab": "newtab.html"},
    "chrome_settings_overrides": {"homepage": "newtab.html"},
    "omnibox": {"keyword": "gs"},
    # Gaian Search answers at both: the site's front address is where the browser's own
    # search sends people (settings/search-config-v2.json: https://gaianexchange.com/#q=...)
    "content_scripts": [{"matches": ["https://gaianexchange.com/", "https://gaianexchange.com/gaian-search/*"],
                         "js": ["ai/ai-page.js"], "css": ["ai/ai-page.css"], "run_at": "document_idle"}],
    # Parts only a built-in add-on may have: the AI reaches the browser's own engine,
    # the import reads Firefox's files on this computer
    "experiment_apis": {
        "gaianAI": {"schema": "ai/schema.json", "parent": {
            "scopes": ["addon_parent"], "script": "ai/api.js", "paths": [["gaianAI"]], "events": ["startup"]}},
        "gaianImport": {"schema": "import/schema.json", "parent": {
            "scopes": ["addon_parent"], "script": "import/api.js", "paths": [["gaianImport"]]}},
    },
}

# The start and new-tab page is made from the website's own front page, so the
# browser's look never falls behind the website's (it had, by 2026-12-05: the
# old cards and "Shop" while the site had its menu, "Books" and the games card).
# Taken from the website project: its style sheet, and from its front page the
# top bar with the "Everything from Gaian" menu, the heading, the search bar,
# the Gaian Games card and the footer links. If the front page loses one of
# these, this stops with a message instead of quietly building an old page.
import re
site = Path.home() / "Projects/gaian-search-site/src"
front = (site / "index.html").read_text()


def part(pattern, what):
    found = re.search(pattern, front, re.S)
    if not found:
        sys.exit(f"make-builtin-addon.py: the website's front page has no {what} any more, "
                 "so the start page can't be made to match it. Look at how src/index.html changed.")
    # Links to the website's own pages become full addresses
    return re.sub(r'href="(?!https?:|mailto:|#)([^"]*)"',
                  lambda x: 'href="https://gaianexchange.com/' + ("" if x.group(1) in ("./", ".") else x.group(1)) + '"',
                  found.group(0))


start = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>New tab</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="site.css">
  <link rel="stylesheet" href="start.css">
</head>
<body class="site start">
  {part(r'<div class="topbar" id="topbar">.*?</nav>\s*</div>', "top bar")}
  {part(r'<header class="masthead site-head">.*?</header>', "heading")}
  <main class="page">
    {part(r'<form id="form" class="searchbar" role="search">.*?</form>', "search bar")}
    <p class="start-note">Your words go after the “#” in the address, so Gaian's server never receives them.</p>
    <p class="start-gravity"><button type="button" id="ask-gravity" class="quiet" hidden
      title="Opens your question in Gaianmira on this computer. Only what you typed goes, and you send it from Gaianmira.">Ask Gaianmira instead</button></p>
    <p id="gravity-status" aria-live="polite" hidden></p>
    <section id="welcome" class="empty">
      <p>Already hold a certification? <a href="https://gaianexchange.com/register/">List your business on Gaian Search</a>; it's free.</p>
      <p class="addon-line">Coming from Firefox? <a href="import/import.html">Bring your bookmarks and passwords</a>.</p>
    </section>
    {part(r'<a class="games-card".*?</a>', "Gaian Games card")}
  </main>
  <footer class="site-foot">
    {part(r'<nav class="foot-links".*?</nav>', "footer links")}
    <p>No accounts, no ads, no tracking. Gaian Search keeps nothing about you.
      <a href="https://gaianexchange.com/privacy.html">How it works</a>.</p>
  </footer>
  <script src="shared.js"></script>
  <script src="start.js"></script>
</body>
</html>
"""
(ext / "newtab.html").write_text(start)
shutil.copy2(site / "site.css", ext / "site.css")
for name in ("start.css", "start.js"):
    shutil.copy2(here / "start" / name, ext / name)
for pic in re.findall(r'images/[A-Za-z0-9_.-]+', start):
    if not (ext / pic).exists():           # the add-on has the logos; the website has the rest
        if not (site / pic).exists():
            sys.exit(f"make-builtin-addon.py: the start page needs {pic}, which neither the add-on nor the website has.")
        shutil.copy2(site / pic, ext / pic)
(ext / "manifest.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
print(f"Built-in Gaian companion: {sum(1 for _ in ext.rglob('*') if _.is_file())} files")

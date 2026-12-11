# Gaian browser

Gaian is a private web browser for Linux from Gaian LLC
([gaianexchange.com](https://gaianexchange.com)). It is built from Mozilla's
open-source Firefox ESR code, with Gaian's own name, settings and parts.

**Gaian and Gaian LLC are not officially associated with Mozilla or its
products.** "Firefox" and "Mozilla" are trademarks of the Mozilla Foundation;
Gaian uses neither name nor logo for itself.

## What Gaian changes

- **Privacy settings:** telemetry, studies, sponsored content, search
  suggestions, prefetching and Google's Safe Browsing are off; strict tracking
  protection and HTTPS-only mode are on (see `branding/gaian/pref/`).
- **Search:** Gaian Search is the default; Google is not offered.
- **Add-ons:** uBlock Origin and Gaian Search are installed from Mozilla's
  signed copies on first start, and Firefox keeps them updated from
  addons.mozilla.org.
- **Built-in companion** (`builtin/`): the start page, the AI answers on Gaian
  Search's page (a model that runs on your own computer), and "Bring your
  things from Firefox".
- **Updates:** Gaian updates itself from gaianexchange.com, and accepts only
  update files signed with Gaian's own keys (`update-key/` holds the public
  halves; the private keys never leave the owner's encrypted drive).
- Each change to Firefox's own code is one small patch in `patches/`.

## Building it

```
scripts/fetch-source.sh 153.9.0esr     # Mozilla's source; its signature is checked
scripts/prepare.sh 153.9.0esr          # branding, companion, patches
scripts/build.sh 153.9.0esr            # about 30 minutes the first time
scripts/install-settings.sh            # the add-ons and their settings
python3 scripts/check-settings.py      # every setting, read back from the running browser
```

## License

Gaian's patches, scripts and other files here are under the Mozilla Public
License 2.0 (`LICENSE`), like the Firefox code they change. Firefox's own
source is available from Mozilla:
https://archive.mozilla.org/pub/firefox/releases/

## Security

Please report security problems to **support@gaianexchange.com**.

/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// This file contains branding-specific prefs.

pref("startup.homepage_override_url", "");
pref("startup.homepage_welcome_url", "");
pref("startup.homepage_welcome_url.additional", "");
// The time interval between checks for a new version (in seconds)
pref("app.update.interval", 86400); // 24 hours
// Give the user x seconds to react before showing the big UI. default=24 hours
pref("app.update.promptWaitTime", 86400);
// URL user can browse to manually if for some reason all update installation
// attempts fail.
pref("app.update.url.manual", "https://gaianexchange.com");
// A default value for the "More information about this update" link
// supplied in the "An update is available" page of the update wizard.
pref("app.update.url.details", "https://gaianexchange.com");

// The number of days a binary is permitted to be old
// without checking for an update.  This assumes that
// app.update.checkInstallTime is true.
pref("app.update.checkInstallTime.days", 2);

// Give the user x seconds to reboot before showing a badge on the hamburger
// button. default=immediately
pref("app.update.badgeWaitTime", 0);

// Number of usages of the web console.
// If this is less than 5, then pasting code into the web console is disabled
pref("devtools.selfxss.count", 5);

// ---------------------------------------------------------------------------
// Gaian's own defaults (phase 1). People can still change these in settings or
// about:config; nothing here is locked. The rest is in settings/policies.json.
// ---------------------------------------------------------------------------

// Don't look up or fetch pages nobody asked for (the new-tab page made Firefox
// look up dozens of news sites, advertisers and a tracker within 90 seconds).
pref("network.dns.disablePrefetch", true);
pref("network.dns.disablePrefetchFromHTTPS", true);
pref("network.prefetch-next", false);

// Don't check in with outside servers just to learn about the network or region.
pref("network.connectivity-service.enabled", false);   // looked up example.org and others
pref("browser.region.update.enabled", false);         // asked location.services.mozilla.com
pref("browser.region.network.url", "");

// Google's video-protection plugin (Widevine, needed by Netflix and similar)
// is off by default: it's downloaded from Google's servers. Turning on
// "Play DRM-controlled content" in Settings brings it back.
pref("media.eme.enabled", false);
pref("media.gmp-widevinecdm.enabled", false);

// No add-on or feature recommendations fetched from Mozilla.
pref("browser.discovery.enabled", false);
pref("extensions.htmlaboutaddons.recommendations.enabled", false);

// The new-tab page's story feed (Mozilla's sponsored and recommended stories).
pref("browser.newtabpage.activity-stream.discoverystream.enabled", false);

// Tell websites not to sell or share your data (Global Privacy Control).
pref("privacy.globalprivacycontrol.enabled", true);

// No "warm-up" connections to sites before you go to them (at startup these
// reached Google, Firefox's built-in default search, before Gaian's own default
// was applied).
pref("network.http.speculative-parallel-limit", 0);
pref("browser.urlbar.speculativeConnect.enabled", false);
pref("browser.places.speculativeConnect.enabled", false);

// Mozilla's remote experiment system and remote updates to built-in add-ons:
// Gaian's changes reach people only through Gaian's own releases.
pref("app.normandy.enabled", false);
pref("extensions.systemAddon.update.enabled", false);

// Don't fetch Google's video-protection plugin in the background (see above;
// it was still downloaded with the plugin switched off).
pref("media.gmp-widevinecdm.autoupdate", false);
pref("media.gmp-widevinecdm.allow-chromium-update", false);

// ---------------------------------------------------------------------------
// What used to be in a policy file. Firefox's policy file is meant for
// workplace IT and makes Firefox say "Your browser is being managed by your
// organization", which isn't true for Gaian. So these are plain defaults.
// ---------------------------------------------------------------------------

// No telemetry
pref("datareporting.healthreport.uploadEnabled", false);
pref("datareporting.policy.dataSubmissionEnabled", false);
pref("datareporting.usage.uploadEnabled", false);
pref("toolkit.telemetry.enabled", false);
pref("toolkit.telemetry.archive.enabled", false);
pref("toolkit.telemetry.unified", false);

// No studies or feature/add-on recommendation messages
pref("app.shield.optoutstudies.enabled", false);
// No remote feature rollouts from Mozilla (Nimbus)
pref("nimbus.rollouts.enabled", false);
pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.addons", false);
pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.features", false);
pref("browser.preferences.moreFromMozilla", false);
pref("browser.aboutwelcome.enabled", false);

// No Mozilla account or sync
pref("identity.fxaccounts.enabled", false);

// New-tab page: search and your own shortcuts only; nothing sponsored, no
// stories, no weather (which asked for your location)
pref("browser.newtabpage.activity-stream.showSearch", true);
pref("browser.newtabpage.activity-stream.feeds.topsites", true);
pref("browser.newtabpage.activity-stream.showSponsoredTopSites", false);
pref("browser.newtabpage.activity-stream.showSponsored", false);
pref("browser.newtabpage.activity-stream.showSponsoredCheckboxes", false);
pref("browser.newtabpage.activity-stream.feeds.section.topstories", false);
pref("browser.newtabpage.activity-stream.feeds.section.highlights", false);
pref("browser.newtabpage.activity-stream.showWeather", false);
pref("browser.newtabpage.activity-stream.widgets.weather.enabled", false);

// Address bar: no sponsored or online suggestions, and the words you type
// aren't sent to the search engine as you type
pref("browser.urlbar.suggest.quicksuggest.sponsored", false);
pref("browser.urlbar.suggest.quicksuggest.all", false);
pref("browser.urlbar.quicksuggest.online.enabled", false);
pref("browser.search.suggest.enabled", false);
pref("browser.urlbar.suggest.searches", false);

// AI: features that run on your own computer stay available (translation,
// image descriptions in PDFs); features that send pages to cloud AI are off
pref("browser.ai.control.default", "blocked");
pref("browser.ai.control.translations", "available");
pref("browser.ai.control.pdfjsAltText", "available");
pref("browser.ai.control.sidebarChatbot", "blocked");
pref("browser.ai.control.linkPreviewKeyPoints", "blocked");
pref("browser.ai.control.smartTabGroups", "blocked");
pref("browser.ai.control.smartWindow", "blocked");
pref("browser.ml.chat.enabled", false);
pref("browser.ml.linkPreview.enabled", false);
pref("browser.tabs.groups.smart.userEnabled", false);

// Protection
pref("browser.contentblocking.category", "strict");
pref("dom.security.https_only_mode", true);
pref("network.captive-portal-service.enabled", false);
pref("network.trr.mode", 5);   // encrypted DNS not sent to an outside company unless you choose one

// No Mozilla welcome or "what's new" pages
pref("startup.homepage_welcome_url", "");
pref("startup.homepage_override_url", "");

// Strict tracking protection: a new profile starts on "Strict" through
// patches/0003-start-on-strict-protection.patch (with the category default above);
// Firefox then applies its own strict bundle of settings.

// Quad9 switch. Secure lookups ("DNS over HTTPS") stay off by default (above).
// When someone turns them on in Settings > Privacy and security, the provider
// offered is Quad9: a Swiss nonprofit that refuses to look up known malware and
// phishing sites and says it keeps no personal data. Quad9 then sees the names
// of the sites that person visits (instead of their internet provider).
pref("doh-rollout.provider-list", "[{\"uri\":\"https://dns.quad9.net/dns-query\",\"UIName\":\"Quad9 (blocks known malware and phishing sites)\"}]");
pref("network.trr.default_provider_uri", "https://dns.quad9.net/dns-query");

// Firefox's own "Block dangerous and deceptive content" needs Google's lists and
// a Google key built into the browser, which Gaian doesn't have, so it could
// never work here. It's shown as off so Settings tells the truth. Gaian's
// malware and phishing protection is the built-in uBlock Origin with the
// Malicious URL and Phishing URL blocklists on.
pref("browser.safebrowsing.malware.enabled", false);
pref("browser.safebrowsing.phishing.enabled", false);
pref("browser.safebrowsing.downloads.enabled", false);

// Settings' security checkup: don't warn about Gaian's deliberate choices
// (secure DNS off until the person turns on the Quad9 switch; Google's lists
// replaced by uBlock's).
pref("browser.preferences.config_warning.warningDoH.dismissed", true);
pref("browser.preferences.config_warning.warningSafeBrowsing.dismissed", true);

// Leftovers from Firefox that don't apply to Gaian: Mozilla's "Firefox Labs"
// experiments page, and the note about Firefox's redesigned settings.
pref("browser.preferences.experimental.hidden", true);
pref("browser.settings-redesign.promo.dismissed", true);

// Gaian's start page is the starfield Gaian Search page (built-in Gaian Search).
pref("browser.startup.page", 1);

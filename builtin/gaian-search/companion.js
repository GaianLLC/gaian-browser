"use strict";
/* Gaian's built-in companion: "gs" in the address bar, then your words, opens
   Gaian Search on gaianexchange.com with them after the "#", so they never
   reach a server (the same as the start page's search box). Words that end
   in a ZIP code or ", ST" are passed as the place. */
const GS_SITE = "https://gaianexchange.com/";

browser.omnibox.setDefaultSuggestion({ description: "Search Gaian Search for “%s”" });

function gsAddress(text) {
  let q = (text || "").trim(), place = "";
  const at = q.match(/^(.*?)\s+(?:in|near)\s+(.+)$/i) || q.match(/^(.*?)\s+(\d{5})$/);
  if (at && at[1].trim()) {
    q = at[1].trim();
    place = at[2].trim();
  }
  const words = [q && "q=" + encodeURIComponent(q), place && "place=" + encodeURIComponent(place)].filter(Boolean).join("&");
  return words ? GS_SITE + "#" + words : GS_SITE;
}

browser.omnibox.onInputEntered.addListener((text, disposition) => {
  const url = gsAddress(text);
  if (disposition === "currentTab") browser.tabs.update({ url });
  else browser.tabs.create({ url, active: disposition === "newForegroundTab" });
});

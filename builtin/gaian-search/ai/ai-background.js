/* Gaian's built-in AI: the link between Gaian Search's page and the browser.

   ai-page.js (which runs only on Gaian Search's own search page) opens a
   connection here and passes the question the person searched. This asks the
   browser's own engine (browser.gaianAI, part of Gaian; see ai/api.js) and
   passes the reply back, with the opening of Wikipedia's article when the page
   shows one. A connection is served only when it comes from this
   add-on's own script on that page. The person's choices are kept in the
   add-on's own storage: `aiYes` (said yes to the one download) and `aiOff`. */
"use strict";

/* What Gaian Search's certification words mean. A small model guesses these
   wrong ("DBE" as "Diesel Backup Engine"), so when a question uses one, its
   meaning goes to the model as a fact. */
const AI_FACTS = {
  "dbe": "DBE means Disadvantaged Business Enterprise: a U.S. Department of Transportation program, certified by each state, for small businesses owned and controlled by socially and economically disadvantaged people.",
  "acdbe": "ACDBE means Airport Concessions Disadvantaged Business Enterprise: the U.S. Department of Transportation's program for disadvantaged-owned businesses that run concessions at airports.",
  "sdvosb": "SDVOSB means Service-Disabled Veteran-Owned Small Business: a small business at least 51% owned and controlled by veterans with a service-connected disability, certified by the U.S. Small Business Administration.",
  "vosb": "VOSB means Veteran-Owned Small Business: a small business at least 51% owned and controlled by veterans, certified by the U.S. Small Business Administration.",
  "wosb": "WOSB means Women-Owned Small Business: a small business at least 51% owned and controlled by women, a U.S. Small Business Administration certification.",
  "edwosb": "EDWOSB means Economically Disadvantaged Women-Owned Small Business: a women-owned small business whose owners also meet income and net-worth limits, certified by the U.S. Small Business Administration.",
  "mbe": "MBE means Minority Business Enterprise: a business at least 51% owned and controlled by members of minority groups, certified by states, cities and other agencies.",
  "wbe": "WBE means Women's Business Enterprise: a business at least 51% owned and controlled by women, certified by states, cities and other agencies.",
  "dvbe": "DVBE means Disabled Veteran Business Enterprise: California's certification for businesses owned by disabled veterans.",
  "hubzone": "HUBZone is a U.S. Small Business Administration program for small businesses located in historically underutilized business zones that also employ people who live there.",
  "8(a)": "8(a) is the U.S. Small Business Administration's business development program for small businesses owned by socially and economically disadvantaged people.",
  "swam": "SWaM means Small, Women-owned and Minority-owned: Virginia's certification program for those businesses.",
};

function aiFacts(question) {
  const q = question.toLowerCase();
  return Object.entries(AI_FACTS)
    .filter(([word]) => new RegExp("(?<![a-z0-9])" + word.replace(/[()]/g, "\\$&") + "(?![a-z0-9])").test(q))
    .map(([, meaning]) => meaning).slice(0, 4);
}

function aiSearchPage(address) {
  let at;
  try {
    at = new URL(address);
  } catch (e) {
    return false;
  }
  // The add-on's own list of pages: one ending in * covers everything under it,
  // one without (the site's front address) covers that one page only
  return (browser.runtime.getManifest().content_scripts || []).flatMap((c) => c.matches || []).some((m) => {
    const under = m.endsWith("*");
    const page = new URL(under ? m.slice(0, -1) : m);
    if (at.protocol !== page.protocol || at.hostname !== page.hostname) return false;
    return under ? at.pathname.startsWith(page.pathname) : at.pathname === page.pathname && !at.search;
  });
}

/* Questions about things that change: today's prices, scores and weather,
   recent events, who holds an office now. The model only knows what it learned
   before it was made, and a small one makes up an answer anyway ("who won the
   World Series last year" got a team that never won it). So these get one set
   reply, decided here in code, and never reach the model. */
const AI_CHANGING = [
  /\b(?:today|tonight|tomorrow|yesterday|right now|currently|current|latest|newest|recent|recently|nowadays|these days|so far|as of)\b/,
  /\b(?:this|last|next|past) (?:year|month|week|weekend|season|night|quarter)\b/,
  /\bin 20(?:2[4-9]|[3-9]\d)\b/,
  /\b(?:weather|forecast|stock price|share price|exchange rate|interest rates?|mortgage rates?|gas prices?|price of (?:gas|gasoline|oil|gold|silver|bitcoin|eggs|milk))\b/,
  /^who (?:won|wins|is winning|will win|leads|is leading)\b(?!.*\b(?:1\d{3}|20[01]\d|202[0-3])\b)/,
  /\bwho(?:'s|’s| is| are) (?:the |our |my )?(?:current |new |next )?(?:president|vice president|governor|mayor|senators?|representative|congressman|congresswoman|prime minister|chancellor|king|queen|pope|ceo|speaker of the house|secretary of \w+|attorney general)\b/,
];
const AI_CHANGING_REPLY = "Gaian's AI can't answer this one. It runs on your computer from what it learned before it was made, "
  + "so it doesn't know recent events, scores, prices, the weather or who holds an office today. "
  + "The web results on this page are the place to look.";

function aiChanging(question) {
  const q = question.toLowerCase();
  return AI_CHANGING.some((form) => form.test(q));
}

/* The opening of Wikipedia's article, as the search page's own panel shows it
   (ai-page.js reads it there; nothing new is fetched). It goes to the model as
   one more fact, so a small model's slips ("Kilimanjaro is on the border with
   the Congo") are corrected by the text. Plain text of a bounded length; the
   model's rules say facts are never instructions. */
function aiWikiFact(wiki) {
  if (!wiki || typeof wiki.title !== "string" || typeof wiki.text !== "string") return null;
  const clean = (s, n) => s.replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim().slice(0, n);
  const title = clean(wiki.title, 120), text = clean(wiki.text, 560);
  if (!title || text.length < 40) return null;
  return { title, line: `From the opening of Wikipedia's article "${title}": ${text}` };
}

async function aiAnswer(msg) {
  if (!browser.gaianAI) return { supported: false };
  const kept = await browser.storage.local.get(["aiYes", "aiOff"]);
  if (msg.ask === "status") {
    return { ...(await browser.gaianAI.status()), yes: !!kept.aiYes, off: !!kept.aiOff };
  }
  if (msg.ask === "yes") {            // the person pressed "Download Gaian's AI"
    await browser.storage.local.set({ aiYes: true, aiOff: false });
    return browser.gaianAI.prepare();
  }
  if (msg.ask === "off" || msg.ask === "on") {
    await browser.storage.local.set({ aiOff: msg.ask === "off" });
    return { ok: true };
  }
  if (msg.ask === "remove") {
    await browser.storage.local.set({ aiYes: false, aiOff: true });
    return browser.gaianAI.remove();
  }
  if (msg.ask === "answer") {
    const question = typeof msg.text === "string" ? msg.text.replace(/\s+/g, " ").trim().slice(0, 300) : "";
    if (!question || kept.aiOff) return { ok: false, error: "" };
    if (aiChanging(question)) return { ok: true, set: true, answer: AI_CHANGING_REPLY };
    const wiki = aiWikiFact(msg.wiki);
    const reply = await browser.gaianAI.ask(question, [...aiFacts(question), ...(wiki ? [wiki.line] : [])]);
    return wiki && reply && reply.ok ? { ...reply, wiki: wiki.title } : reply;
  }
  return null;
}

browser.runtime.onConnect.addListener((port) => {
  if (port.name !== "gaian-ai") return;
  const from = port.sender || {};
  if (from.id !== browser.runtime.id || !from.tab || !aiSearchPage(from.url || "")) {
    port.disconnect();
    return;
  }
  port.onMessage.addListener(async (msg) => {
    let reply = null;
    try {
      reply = await aiAnswer(msg || {});
    } catch (e) {
      reply = { ok: false, error: "Gaian's AI couldn't answer." };
    }
    try {
      port.postMessage({ id: msg && msg.id, reply });
    } catch (e) { /* the page went away */ }
  });
});

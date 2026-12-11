/* Gaian's built-in AI on Gaian Search's page.

   Runs only on Gaian Search's own search page (the add-on's one match). When
   the search is a question ("what is a heat pump"), it shows a box above the
   results with a few sentences written on this computer by Gaian's AI. The
   first time, the box only offers the one download and waits for a yes.
   Everything is drawn as plain text. It reads the search words from the
   page's address, and from the page only the title and opening lines of its
   Wikipedia panel (wikipediaOnPage), which go to the AI as a fact. */
(function () {
  "use strict";
  if (typeof browser === "undefined" || document.getElementById("gaian-ai-answer")) return;

  // The same test as the page's own questionTopic() (the add-on's shared.js): keep the two alike
  const QUESTION_FORMS = [
    /^what does (.+?) mean$/,
    /^how (?:does|do|did) (.+?) work$/,
    /^(?:what|who|where)(?:'s|’s| is| are| was| were) (.+)$/,
    /^(?:define|definition of|meaning of|explain) (.+)$/,
    /^(.+?) (?:meaning|definition)$/,
  ];
  const ASK_START = /^(?:what|who|whom|whose|where|when|why|how|which)\b/;
  const ASK_HELPER = /^(?:is|are|was|were|am|do|does|did|can|could|should|would|will|shall|may|might|must|has|have|had) (?:i|we|you|it|they|he|she|there|this|that|these|those|a|an|the|my|our|your|his|her|its|their)\b/;
  const isQuestion = (query) => {
    const asked = (query || "").toLowerCase().replace(/\s+/g, " ").trim();
    const q = asked.replace(/[?.!\s]+$/, "");
    for (const form of QUESTION_FORMS) {
      const m = q.match(form);
      if (m) return m[1].replace(/^(?:a|an|the) /, "").trim().length >= 2;
    }
    const n = q.split(" ").length;
    return n >= 3 && ((asked.endsWith("?")) || ASK_START.test(q) || ASK_HELPER.test(q));
  };
  const searched = () => {
    try {
      return (new URLSearchParams(location.hash.replace(/^#/, "")).get("q") || "").replace(/\s+/g, " ").trim().slice(0, 300);
    } catch (e) {
      return "";
    }
  };

  // ---- talking to the add-on (one connection; replies matched by number)
  let port = null, nextId = 0;
  const waiting = new Map();
  function say(ask, text, wiki) {
    return new Promise((resolve) => {
      try {
        if (!port) {
          port = browser.runtime.connect({ name: "gaian-ai" });
          port.onMessage.addListener((m) => { const done = waiting.get(m.id); waiting.delete(m.id); if (done) done(m.reply); });
          port.onDisconnect.addListener(() => { port = null; waiting.forEach((done) => done(null)); waiting.clear(); });
        }
        const id = ++nextId;
        waiting.set(id, resolve);
        port.postMessage({ id, ask, text, wiki });
      } catch (e) {
        resolve(null);
      }
    });
  }

  // ---- the box
  const box = document.createElement("div");
  box.id = "gaian-ai-answer";
  box.className = "gaian-ai-answer";
  box.hidden = true;
  box.setAttribute("aria-live", "polite");
  const wiki = document.getElementById("web-answer");
  const results = document.getElementById("businesses");
  if (!(wiki || results)) return;
  // On a wide window the page shows its Wikipedia answer as a panel to the right
  // of the results (it floats); this box then goes after it, so the two start
  // level. On a narrow window it goes above the Wikipedia answer.
  function place() {
    const aside = wiki && results && getComputedStyle(wiki).float !== "none";
    const before = aside ? results : wiki || results;
    if (before.parentNode && box.nextElementSibling !== before) before.parentNode.insertBefore(box, before);
  }
  place();
  window.addEventListener("resize", place);

  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const button = (label, cls, run) => { const b = el("button", cls, label); b.type = "button"; b.addEventListener("click", run); return b; };
  function draw(parts) {
    box.replaceChildren();
    box.hidden = !parts;
    if (!parts) return;
    const from = el("p", "ai-from");
    from.append(el("strong", "", "Gaian's AI"), " · on this computer");
    box.append(from, ...parts.filter(Boolean));
  }

  let turn = 0, shownFor = null;

  async function show(q) {
    const mine = ++turn;
    const current = () => mine === turn;
    const status = await say("status");
    if (!current()) return;
    // For checks and for anyone looking at the page's source: why the box is or isn't showing
    box.dataset.ai = !status ? "no reply from the add-on" : status.supported ? status.state : "not on this computer: " + (status.why || "not built in");
    if (!status || !status.supported) return draw(null);
    if (status.off) {
      return draw([el("p", "ai-line", "Gaian's AI is off."), actions([button("Turn it on", "ai-link", async () => { await say("on"); show(q); })])]);
    }
    if (status.state === "failed") return drawProblem(status.error);
    if (!status.here && status.state !== "downloading" && status.state !== "starting") {
      const size = (status.megabytes / 1000).toFixed(1);
      return draw([
        el("p", "ai-text", "Gaian's AI can answer this question on your own computer."),
        el("p", "ai-note", `It needs one download of about ${size} GB (the model ${status.model}), kept on this computer. ` +
          "After that it works without the internet, and nothing you ask is sent anywhere. It can be wrong."),
        status.room ? null : el("p", "ai-note", "There isn't enough free space on this computer for it right now."),
        actions([
          status.room ? button("Download Gaian's AI", "ai-yes", async () => { const r = await say("yes"); if (r && r.ok === false) drawProblem(r.error); else wait(q, mine); }) : null,
          button("Not now", "ai-link", () => draw(null)),
          button("Don't offer this", "ai-link", async () => { await say("off"); draw(null); }),
        ]),
      ]);
    }
    if (status.state === "downloading" || status.state === "starting") return wait(q, mine);
    answer(q, mine);
  }

  function actions(buttons) {
    const row = el("p", "ai-actions");
    row.append(...buttons.filter(Boolean));
    return row;
  }

  // A problem is never the last word: the person can try again (a failed download starts over)
  function drawProblem(text) {
    const q = shownFor;
    draw([
      el("p", "ai-line", text || "Gaian's AI couldn't start."),
      actions([
        button("Try again", "ai-link", async () => {
          const mine = ++turn;
          draw([el("p", "ai-line", "Starting Gaian's AI…")]);
          const r = await say("yes");
          if (mine !== turn) return;
          if (r && r.ok === false) drawProblem(r.error); else wait(q, mine);
        }),
        button("Turn off Gaian's AI", "ai-link", async () => { await say("off"); draw(null); }),
      ]),
    ]);
  }

  // The download, then the engine starting: shown as it goes
  async function wait(q, mine) {
    for (;;) {
      const status = await say("status");
      if (mine !== turn) return;
      if (!status) return draw(null);
      if (status.state === "failed") return drawProblem(status.error);
      if (status.state === "ready" || (status.here && status.state !== "downloading" && status.state !== "starting")) break;
      draw([el("p", "ai-line", status.state === "downloading" ? `Downloading Gaian's AI… ${status.percent}%` : "Starting Gaian's AI…")]);
      await new Promise((r) => setTimeout(r, 1000));
    }
    answer(q, mine);
  }

  /* What the page's own Wikipedia panel says about this search: its title and
     opening lines. The page asks Wikipedia itself (when "Also search the web" is
     on); this waits up to four seconds for that to settle and fetches nothing. */
  async function wikipediaOnPage(mine) {
    const summary = document.getElementById("web-summary");
    const until = Date.now() + 4000;
    while (Date.now() < until && mine === turn) {
      const said = summary ? summary.textContent.trim() : "";
      if (said && !/Searching/.test(said)) break;
      await new Promise((r) => setTimeout(r, 150));
    }
    const panel = document.getElementById("web-answer");
    if (!panel || panel.hidden) return null;
    const read = (s) => ((panel.querySelector(s) || {}).textContent || "").replace(/\s+/g, " ").trim();
    const title = read(".web-answer-title"), text = read(".web-answer-text");
    return title && text ? { title, text } : null;
  }

  async function answer(q, mine) {
    draw([el("p", "ai-line", "Writing an answer…")]);
    const wiki = await wikipediaOnPage(mine);
    if (mine !== turn) return;
    const reply = await say("answer", q, wiki);
    if (mine !== turn) return;
    if (!reply || !reply.ok) {
      return reply && reply.error ? drawProblem(reply.error) : draw(null);
    }
    draw([
      el("p", "ai-text", reply.answer),
      el("p", "ai-note", reply.set ? "A set reply from Gaian: the AI wasn't asked."
        : (reply.cut ? "This answer was cut short. " : "") + (reply.wiki
          ? `Written on this computer by Gaian's AI (${reply.model}), which was given the opening of Wikipedia's article “${reply.wiki}”. It can be wrong: check anything that matters.`
          : `Written on this computer by Gaian's AI (${reply.model}), not from the web. It can be wrong: check anything that matters.`)),
      actions([
        button("Turn off Gaian's AI", "ai-link", async () => { await say("off"); draw(null); }),
        button("Remove it from this computer", "ai-link", async () => {
          draw([el("p", "ai-line", "Removing Gaian's AI…")]);
          const r = await say("remove");
          draw([el("p", "ai-line", r && r.ok ? "Gaian's AI was removed from this computer." : "It couldn't be removed.")]);
        }),
      ]),
    ]);
  }

  // The page changes its search without loading again, so look at the address now and then
  function look() {
    const q = searched();
    const question = isQuestion(q) ? q : "";
    if (question === shownFor) return;
    shownFor = question;
    turn++;
    draw(null);
    if (question) show(question);
  }
  window.addEventListener("hashchange", look);
  window.addEventListener("popstate", look);
  setInterval(look, 500);
  look();
})();

"use strict";
/* Gaian's start and new-tab page. It is made at build time from the website's
   own front page (builtin/make-builtin-addon.py), so the two look alike. A
   search opens Gaian Search on gaianexchange.com with the words after "#", so
   they never reach a server. */
const SITE = "https://gaianexchange.com/";

document.getElementById("form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = document.getElementById("q").value.trim();
  const place = (document.getElementById("place") || { value: "" }).value.trim();
  const words = [q && "q=" + encodeURIComponent(q), place && "place=" + encodeURIComponent(place)].filter(Boolean).join("&");
  location.href = words ? SITE + "#" + words : SITE;
});

/* Ask Gravity: the question goes to Gravity on this computer, into a new
   conversation's box; the person sends it from there. */
if (typeof canAskGravity === "function" && canAskGravity()) {
  const ask = document.getElementById("ask-gravity");
  const status = document.getElementById("gravity-status");
  ask.hidden = false;
  ask.addEventListener("click", () => {
    const q = document.getElementById("q").value.trim();
    status.hidden = false;
    if (!q) {
      status.textContent = "Type a question first.";
      return;
    }
    askGravity({ kind: "question", text: q.slice(0, 2000) }, (text) => { status.textContent = text; });
  });
}

/* The grid button, as on the website: opens "Everything from Gaian"; closes
   on a click elsewhere or Esc. */
(function appsMenu() {
  const btn = document.getElementById("apps-btn"), panel = document.getElementById("apps-panel"), bar = document.getElementById("topbar");
  if (!btn || !panel) return;
  const close = (focus) => {
    if (panel.hidden) return;
    panel.hidden = true;
    btn.setAttribute("aria-expanded", "false");
    if (focus) btn.focus();
  };
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    panel.hidden = !panel.hidden;
    btn.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) panel.querySelector("a").focus();
  });
  document.addEventListener("click", (e) => { if (!panel.contains(e.target)) close(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(true); });
  const shade = () => bar.classList.toggle("scrolled", window.scrollY > 8);
  window.addEventListener("scroll", shade, { passive: true });
  shade();
})();

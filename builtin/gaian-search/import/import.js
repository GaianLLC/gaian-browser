"use strict";
/* "Bring your things from Firefox": lists the Firefox profiles found on this
   computer and brings bookmarks and passwords over when a button is pressed
   (browser.gaianImport, part of Gaian; see import/api.js). Plain text only. */
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
const many = (n, one, more) => `${n.toLocaleString()} ${n === 1 ? one : more}`;

async function show() {
  const box = document.getElementById("found");
  if (!browser.gaianImport) {
    box.replaceChildren(el("p", "muted", "This only works inside the Gaian browser."));
    return;
  }
  const { profiles, gaian } = await browser.gaianImport.find();
  if (!profiles.length) {
    box.replaceChildren(el("p", "", "Gaian didn't find Firefox bookmarks or saved passwords on this computer."));
    return;
  }
  box.replaceChildren(...profiles.map((p) => {
    const card = el("section", "import-card");
    card.append(el("h2", "", profiles.length > 1 ? `Firefox (${p.name})` : "Firefox"),
      el("p", "has", `${many(p.bookmarks, "bookmark", "bookmarks")} and ${many(p.passwords, "saved password", "saved passwords")}.`));
    if (p.bookmarks) {
      const row = el("div", "import-row"), said = el("span", "said");
      const b = el("button", "", "Bring the bookmarks");
      b.type = "button";
      b.addEventListener("click", async () => {
        b.disabled = true;
        said.className = "said";
        said.textContent = "Bringing them over…";
        const r = await browser.gaianImport.bookmarks(p.path);
        b.disabled = false;
        if (!r || !r.ok) { said.className = "said bad"; said.textContent = (r && r.error) || "That didn't work."; return; }
        said.textContent = r.added
          ? `Added ${many(r.added, "bookmark", "bookmarks")}.` + (r.already ? ` ${many(r.already, "was", "were")} already in Gaian.` : "")
          : "Gaian already has all of them.";
      });
      row.append(b, said);
      card.append(row);
    }
    if (p.passwords) {
      const row = el("div", "import-row"), said = el("span", "said");
      if (gaian.passwords) {
        // Gaian has passwords already (after a bring-over and a restart, these are the ones from Firefox)
        said.textContent = `Gaian has ${many(gaian.passwords, "saved password", "saved passwords")}. You can see them under Passwords in Gaian's menu.`;
        row.append(said);
      } else {
        const b = el("button", "", "Bring the passwords");
        b.type = "button";
        b.addEventListener("click", async () => {
          b.disabled = true;
          said.className = "said";
          said.textContent = "Bringing them over…";
          const r = await browser.gaianImport.passwords(p.path);
          if (!r || !r.ok) { b.disabled = false; said.className = "said bad"; said.textContent = (r && r.error) || "That didn't work."; return; }
          said.textContent = `${many(r.count, "saved password is", "saved passwords are")} copied. Gaian needs to close and open again to finish.`;
          const again = el("button", "", "Restart Gaian now");
          again.type = "button";
          again.addEventListener("click", () => browser.gaianImport.restart());
          b.replaceWith(again);
        });
        row.append(b, said);
      }
      card.append(row);
    }
    return card;
  }));
}

document.getElementById("others").addEventListener("click", () => {
  if (browser.gaianImport) browser.gaianImport.others();
});

show().catch(() => {
  document.getElementById("found").replaceChildren(el("p", "", "Something went wrong while looking for Firefox."));
});

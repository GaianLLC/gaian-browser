/* Bringing bookmarks and saved passwords from Firefox into Gaian (the browser side).

   Everything happens on this computer: files are read from a Firefox profile
   here and written into this Gaian profile. Nothing is sent anywhere.

   What this file guarantees, in code:
   - Only profiles it found itself under Firefox's own folders can be named
     (find() lists them; the other calls refuse any other path).
   - Bookmarks are ADDED: read from a copy of Firefox's bookmark file, put in
     the same places (toolbar, menu, other), and an address Gaian already has
     bookmarked is skipped, so doing it twice adds nothing twice. Nothing in
     Gaian is removed or changed.
   - Passwords stay encrypted the whole way. Firefox keeps them in two files
     that belong together (logins.json: the passwords, encrypted; key4.db: the
     key). The pair is copied as it is; this code never shows a password or
     writes one anywhere else, and it never decrypts one. The
     copy is finished when Gaian next starts and reads the two files as its
     own. Because the pair replaces Gaian's own
     pair, it is only done while Gaian has NO saved passwords of its own and
     no primary password; otherwise it refuses and says why. Gaian's own two
     files are kept beside them with ".before-firefox" on their names.
   - Firefox's files are only read, never changed. */
"use strict";

/* global ExtensionAPI, Services, ChromeUtils, Cc, Ci, IOUtils, PathUtils */

// The add-on's privileged scripts share one scope (ai/api.js is the other), so
// everything here lives inside this block and only gaianImport is given out.
{
const lazy = {};
ChromeUtils.defineESModuleGetters(lazy, {
  PlacesUtils: "resource://gre/modules/PlacesUtils.sys.mjs",
  Sqlite: "resource://gre/modules/Sqlite.sys.mjs",
});

/* Where Firefox keeps its profiles, by system (each has a profiles.ini) */
function firefoxFolders() {
  const dir = (key) => { try { return Services.dirsvc.get(key, Ci.nsIFile).path; } catch (e) { return null; } };
  const home = dir("Home");
  const test = Services.prefs.getStringPref("extensions.gaian.import.folder", "");     // a check may point it at a copy
  if (test) return [test];
  const out = [];
  if (Services.appinfo.OS === "WINNT") {
    if (dir("AppData")) out.push(PathUtils.join(dir("AppData"), "Mozilla", "Firefox"));
  } else if (Services.appinfo.OS === "Darwin") {
    if (dir("ULibDir")) out.push(PathUtils.join(dir("ULibDir"), "Application Support", "Firefox"));
  } else if (home) {
    out.push(PathUtils.join(home, ".mozilla", "firefox"), PathUtils.join(home, ".config", "mozilla", "firefox"),
      PathUtils.join(home, "snap", "firefox", "common", ".mozilla", "firefox"),
      PathUtils.join(home, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox"));
  }
  return out;
}

async function readText(path) {
  try { return await IOUtils.readUTF8(path); } catch (e) { return null; }
}

/* The profiles a folder's profiles.ini names: [{ name, path }] */
async function profilesIn(folder) {
  const ini = await readText(PathUtils.join(folder, "profiles.ini"));
  if (!ini) return [];
  const found = [];
  let cur = null;
  for (const raw of ini.split(/\r?\n/)) {
    const line = raw.trim();
    const head = line.match(/^\[(.+)\]$/);
    if (head) { cur = /^Profile/i.test(head[1]) ? {} : null; if (cur) found.push(cur); continue; }
    const pair = line.match(/^([A-Za-z]+)=(.*)$/);
    if (cur && pair) cur[pair[1]] = pair[2];
  }
  return found.filter((p) => p.Path).map((p) => ({
    name: p.Name || "Firefox",
    path: p.IsRelative === "0" ? p.Path : PathUtils.join(folder, ...p.Path.split("/")),
  }));
}

async function savedPasswordCount(profile) {
  const text = await readText(PathUtils.join(profile, "logins.json"));
  if (!text) return 0;
  // Only the number; nothing else is kept. Firefox also keeps a note of each password that was
  // deleted (for its sync); those aren't passwords and aren't counted.
  try { return (JSON.parse(text).logins || []).filter((l) => !l.deleted).length; } catch (e) { return 0; }
}

/* A copy of Firefox's bookmark file, opened to read. Firefox may be running:
   the copy (with its write-ahead file) is a whole picture of the moment. */
async function withBookmarkCopy(profile, work) {
  const tmp = PathUtils.join(PathUtils.tempDir, "gaian-import-" + Date.now() + "-" + Math.floor(Math.random() * 1e6));
  await IOUtils.makeDirectory(tmp);
  try {
    for (const name of ["places.sqlite", "places.sqlite-wal"]) {
      const from = PathUtils.join(profile, name);
      if (await IOUtils.exists(from)) await IOUtils.copy(from, PathUtils.join(tmp, name));
    }
    const db = await lazy.Sqlite.openConnection({ path: PathUtils.join(tmp, "places.sqlite") });
    try {
      return await work(db);
    } finally {
      await db.close();
    }
  } finally {
    await IOUtils.remove(tmp, { recursive: true, ignoreAbsent: true });
  }
}

const SOURCE_ROOTS = { "menu________": "menuGuid", "toolbar_____": "toolbarGuid", "unfiled_____": "unfiledGuid", "mobile______": "unfiledGuid" };

async function firefoxBookmarks(profile) {
  return withBookmarkCopy(profile, async (db) => {
    const rows = await db.execute(`SELECT b.id, b.type, b.parent, b.title, b.guid, p.url
      FROM moz_bookmarks b LEFT JOIN moz_places p ON p.id = b.fk ORDER BY b.parent, b.position`);
    const kids = new Map(), roots = [];
    for (const r of rows) {
      const node = { id: r.getResultByName("id"), type: r.getResultByName("type"), parent: r.getResultByName("parent"),
        title: r.getResultByName("title") || "", guid: r.getResultByName("guid"), url: r.getResultByName("url") };
      if (!kids.has(node.parent)) kids.set(node.parent, []);
      kids.get(node.parent).push(node);
      if (SOURCE_ROOTS[node.guid]) roots.push(node);
    }
    return { kids, roots };
  });
}

function usable(url) {
  if (!url || /^place:/i.test(url)) return false;                 // Firefox's own "smart" entries are searches, not pages
  try { return !!Services.io.newURI(url); } catch (e) { return false; }
}

async function countBookmarks(profile) {
  try {
    const { kids, roots } = await firefoxBookmarks(profile);
    let n = 0;
    const walk = (id) => { for (const k of kids.get(id) || []) { if (k.type === 1 && usable(k.url)) n++; else if (k.type === 2) walk(k.id); } };
    roots.forEach((r) => walk(r.id));
    return n;
  } catch (e) {
    console.error("gaianImport: counting bookmarks:", e);
    return 0;
  }
}

async function findProfiles() {
  const out = [];
  for (const folder of firefoxFolders()) {
    for (const p of await profilesIn(folder)) {
      if (out.some((x) => x.path === p.path)) continue;
      const hasBookmarks = await IOUtils.exists(PathUtils.join(p.path, "places.sqlite"));
      const hasKey = await IOUtils.exists(PathUtils.join(p.path, "key4.db"));
      const passwords = hasKey ? await savedPasswordCount(p.path) : 0;
      const bookmarks = hasBookmarks ? await countBookmarks(p.path) : 0;
      if (!bookmarks && !passwords) continue;
      out.push({ path: p.path, name: p.name, bookmarks, passwords });
    }
  }
  return out;
}

function gaianHasPrimaryPassword() {
  try {
    return Cc["@mozilla.org/security/pk11tokendb;1"].getService(Ci.nsIPK11TokenDB).getInternalKeyToken().hasPassword;
  } catch (e) {
    return false;
  }
}

async function known(profile) {
  return (await findProfiles()).find((p) => p.path === profile) || null;
}

async function addBookmarks(profile) {
  const { kids, roots } = await firefoxBookmarks(profile);
  const here = new Set();
  const mine = await lazy.PlacesUtils.promiseDBConnection();
  for (const r of await mine.execute("SELECT p.url FROM moz_bookmarks b JOIN moz_places p ON p.id = b.fk")) here.add(r.getResultByName("url"));
  let added = 0, already = 0;
  const build = (id) => {
    const out = [];
    for (const k of kids.get(id) || []) {
      if (k.type === 1) {
        if (!usable(k.url)) continue;
        if (here.has(k.url)) { already++; continue; }
        here.add(k.url);
        out.push({ title: k.title, url: k.url });
        added++;
      } else if (k.type === 2) {
        const children = build(k.id);
        if (children.length) out.push({ title: k.title, type: lazy.PlacesUtils.bookmarks.TYPE_FOLDER, children });
      }
    }
    return out;
  };
  for (const root of roots) {
    const children = build(root.id);
    if (children.length) await lazy.PlacesUtils.bookmarks.insertTree({ guid: lazy.PlacesUtils.bookmarks[SOURCE_ROOTS[root.guid]], children });
  }
  return { ok: true, added, already };
}

/* Write a file's bytes into an existing file in place (the browser has the
   key file open; replacing its contents, not the file, is what it sees). */
async function overwrite(from, to) {
  await IOUtils.write(to, await IOUtils.read(from), { mode: (await IOUtils.exists(to)) ? "overwrite" : "create" });
}

async function bringPasswords(profile) {
  const count = await savedPasswordCount(profile);
  if (!count) return { ok: false, error: "That Firefox profile has no saved passwords." };
  if ((await Services.logins.countLoginsAsync("", "", "")) > 0) {
    return { ok: false, error: "Gaian already has saved passwords of its own. Firefox's passwords come with their own key, which would replace Gaian's, so they can only be brought over while Gaian has none. To add them anyway: in Firefox, Passwords → ⋯ → Export Passwords; then in Gaian, Passwords → ⋯ → Import from a File." };
  }
  if (gaianHasPrimaryPassword()) {
    return { ok: false, error: "Gaian has a primary password set. Remove it first (Settings → Privacy & Security), bring the passwords over, then set it again." };
  }
  const mine = PathUtils.profileDir;
  for (const name of ["key4.db", "logins.json"]) {
    const kept = PathUtils.join(mine, name + ".before-firefox");
    if ((await IOUtils.exists(PathUtils.join(mine, name))) && !(await IOUtils.exists(kept))) await IOUtils.copy(PathUtils.join(mine, name), kept);
  }
  await overwrite(PathUtils.join(profile, "key4.db"), PathUtils.join(mine, "key4.db"));
  await overwrite(PathUtils.join(profile, "logins.json"), PathUtils.join(mine, "logins.json"));
  // The password store reads its file when Gaian starts, so the copy is finished by
  // closing and reopening Gaian. (Asking the running store to read the file again
  // makes it save its own, empty, list over the copy first: tried 2026-12-05.)
  return { ok: true, count, restart: true };
}

this.gaianImport = class extends ExtensionAPI {
  getAPI() {
    return {
      gaianImport: {
        /* { profiles: [{ path, name, bookmarks, passwords }], gaian: { passwords, primary } } */
        async find() {
          return { profiles: await findProfiles(),
            gaian: { passwords: await Services.logins.countLoginsAsync("", "", ""), primary: gaianHasPrimaryPassword() } };
        },
        /* { ok, added, already } */
        async bookmarks(profile) {
          if (!(await known(profile))) return { ok: false, error: "That isn't a Firefox profile Gaian found." };
          try {
            return await addBookmarks(profile);
          } catch (e) {
            console.error("gaianImport.bookmarks:", e);
            return { ok: false, error: "The bookmarks couldn't be read from Firefox." };
          }
        },
        /* { ok, count, restart: true } or { ok: false, error }. The passwords are in place after Gaian restarts. */
        async passwords(profile) {
          if (!(await known(profile))) return { ok: false, error: "That isn't a Firefox profile Gaian found." };
          try {
            return await bringPasswords(profile);
          } catch (e) {
            console.error("gaianImport.passwords:", e);
            return { ok: false, error: "The passwords couldn't be brought over." };
          }
        },
        /* The browser's own importer, for Chrome, Edge and other browsers (it can't take from Firefox) */
        async others() {
          const win = Services.wm.getMostRecentWindow("navigator:browser");
          if (!win) return { ok: false };
          win.MigrationUtils.showMigrationWizard(win, { entrypoint: win.MigrationUtils.MIGRATION_ENTRYPOINTS.BOOKMARKS_TOOLBAR });
          return { ok: true };
        },
        /* Close Gaian and open it again (the person pressed the button for it) */
        async restart() {
          Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit | Ci.nsIAppStartup.eRestart);
        },
      },
    };
  }
};
}

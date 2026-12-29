/* Tiles: where the page starts. Each module looks after its own part
 * of it, and redraws when the store says something changed. */
import "./views.js";
import "./preferences.js";
import "./windows.js";
import "./board.js";
import "./sidebar.js";
import "./inspector.js";
import "./topbar.js";
import "./keyboard.js";
import "./dashboard.js";
import "./live.js";
import "./styler.js";
import "./tank.js";
import "./found-panel.js";
import "./grip.js";
import "./link-field.js";
import { $, h, recall } from "./dom.js";
import { findFile } from "./homepage.js";
import { opensOn } from "./opening.js";
import { setPreference } from "./preferences.js";
import { catchUp } from "./save.js";
import { openSettings } from "./settings.js";
import { app, changed, DASHBOARDS, doc, show } from "./store.js";

const LAYOUTS = ["tiles", "list"];
const askedFor = () => new URLSearchParams(location.search).get("view");

// The address says; else what Settings > Appearance says; else a dashboard, if
// that was the last thing open in this browser.
function placeNow() {
  const asked = askedFor();
  if ([...DASHBOARDS, "services", "bookmarks"].includes(asked)) return asked;
  const wanted = opensOn() === "last" ? recall("hg-place") : opensOn();
  return DASHBOARDS.includes(wanted) ? wanted : "services";
}

function cantRead(err, d) {
  $("#board").replaceChildren(h("div", { class: "blank" },
    h("h2", {}, `${d.cfg.file} can't be read`),
    h("p", {}, `${err.message} Fix it in the file and try again, or go back to an earlier version.`),
    h("button", { class: "btn btn--primary", onclick: start }, "Try again"), " ",
    h("button", { class: "btn", onclick: () => openSettings("backups") }, "See backups")));
}

// The dashboard opens on the side last looked at, the editor on what its address says.
function kindAt(place) {
  const asked = app.dashboard ? recall("hg-side") : place;
  return asked === "bookmarks" ? "bookmarks" : "services";
}

// Both files, the one that has to be there first. True once there is something to show.
async function loadBoth(first, other) {
  const rest = other.load().catch(() => { /* said when it's opened */ });
  try {
    await first.load();
  } catch (err) {
    cantRead(err, first);
    return false;
  }
  // Opening on the bookmarks, it isn't to show the services first.
  if (doc() === other) await rest;
  else rest.then(() => changed("load"));
  return true;
}

async function start() {
  const place = placeNow();
  if (!askedFor() && LAYOUTS.includes(opensOn())) setPreference("layout", opensOn());
  history.replaceState({ place }, "");
  app.dashboard = DASHBOARDS.includes(place);
  app.kind = kindAt(place);
  const { services, bookmarks } = app.docs;
  const [first, other] = place === "bookmarks" ? [bookmarks, services] : [services, bookmarks];
  if (!await loadBoth(first, other)) return;
  changed("load");
  if (services.missing && first === services) {
    openSettings("homepage");
    findFile();
  }
}

window.addEventListener("popstate", (e) => show((e.state && e.state.place) || placeNow(), { push: false }));
document.addEventListener("visibilitychange", () => { if (!document.hidden) catchUp(); });
document.documentElement.setAttribute("data-started", "");
start();

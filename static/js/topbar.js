/* The bar over the board: find, undo, and whether everything is saved. */
import { addItem } from "./actions.js";
import { $, $$, recall, setText } from "./dom.js";
import { draftsLeft } from "./drafts.js";
import { toggleMarking } from "./marks-bar.js";
import { openMenu } from "./menu.js";
import { toggleYaml } from "./yaml-panel.js";
import { hasWork, isHeld, resolve } from "./save.js";
import { app, changed, DASHBOARDS, doc, onChange, redo, show, undo } from "./store.js";
import { setPreference } from "./preferences.js";

const search = $("#search");
const state = $("#save-state");
const SHOWN = 2000;
let savedAt = 0;

export function setFilter(text) {
  app.filter = text.trim();
  if (search.value.trim() !== app.filter) search.value = text;
  changed("filter");
}

// "Saving", "Saved" for a moment, or that something is in the way.
function drawSaving(pending) {
  const justSaved = !pending && Date.now() - savedAt < SHOWN;
  document.documentElement.dataset.work = isHeld() ? "held" : pending ? "pending" : "saved";
  const quiet = !isHeld() && !pending && !justSaved;
  state.toggleAttribute("data-quiet", quiet);
  state.disabled = !isHeld();
  state.title = isHeld() ? "See what is in the way" : "";
  if (!quiet) setText($("#save-word"), isHeld() ? "Not saved" : pending ? "Saving" : "Saved");
}

function draw(why) {
  const d = doc();
  const pending = hasWork();
  if (why === "saved") {
    savedAt = Date.now();
    setTimeout(draw, SHOWN + 50);
  }
  drawSaving(pending);
  $("#shell").classList.toggle("is-editing", pending || isHeld() || !!app.selected);
  $("#save-all").hidden = !draftsLeft();
  $("#undo").disabled = !d.past.length;
  $("#redo").disabled = !d.future.length;
  if (!app.dashboard) search.placeholder = `Find a ${d.cfg.item}`;
  if (search.value.trim() !== app.filter) search.value = app.filter;
  $("#search-clear").hidden = !app.filter;
  $(".search kbd").hidden = !!app.filter;
  if (!app.dashboard) document.title = `${isHeld() ? "• " : ""}${d.kind === "bookmarks" ? "Bookmarks" : "Services"}, Tiles`;
}

search.addEventListener("input", () => setFilter(search.value));
search.addEventListener("keydown", (e) => {
  if (app.dashboard) return;   // dashboard.js has its own use for Enter
  const first = $("#board .tile:not([hidden])");
  if ((e.key === "ArrowDown" || e.key === "Enter") && first) { e.preventDefault(); first.focus(); }
});
$("#search-clear").addEventListener("click", () => { setFilter(""); search.focus(); });
$("#undo").addEventListener("click", undo);
$("#redo").addEventListener("click", redo);
state.addEventListener("click", resolve);
$("#show-yaml").addEventListener("click", toggleYaml);
$("#add-item").addEventListener("click", () => { if (app.filter) setFilter(""); addItem(); });
// In a narrow bar, what has no room in it. Found services goes too on a phone, and
// there the dashboard's own buttons.
const crowded = (el) => !el.hidden && getComputedStyle(el).display === "none";
const instead = (id, label, icon) => (crowded($(id)) ? [{ label, icon, run: () => $(id).click() }] : []);
$("#bar-more").addEventListener("click", (e) => openMenu(e.currentTarget, app.dashboard ? [
  ...instead("#dash-recheck", "Refresh all", "refresh"),
  ...instead("#customize", "Customize", "palette"),
  ...instead("#fullscreen", "Full screen", "expand"),
] : [
  { label: "Redo", icon: "redo", disabled: $("#redo").disabled, run: redo },
  { label: "Select several", icon: "select", run: toggleMarking },
  { label: "Edit the YAML", icon: "code", run: toggleYaml },
  ...instead("#found-open", "Found services", "server"),
]));

// Dashboard Mode, or Edit Mode: the file last edited, laid out as Settings >
// Appearance says.
$$(".topbar [data-mode]").forEach((b) => b.addEventListener("click", () => {
  show(b.dataset.mode === "dashboard" ? DASHBOARDS[0] : app.kind);
}));
setPreference("layout", recall("hg-layout", "tiles"));

onChange((why) => { if (why !== "here") draw(why); });

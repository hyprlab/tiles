/* What the page is showing: both files, which one is in front, and the item
 * being edited. Modules change it here and redraw when told it changed. */
import { follow } from "./crossing.js";
import { Doc } from "./doc.js";
import { keep } from "./dom.js";
import { glide } from "./glide.js";
import { dropUndo } from "./toast.js";

export const app = {
  docs: { services: new Doc("services"), bookmarks: new Doc("bookmarks") },
  kind: "services",
  dashboard: false,   // in front of both files; kind is the one it shows (dash-sides.js)
  selected: null,
  marking: false,      // several are being picked out (marks.js), and which
  marked: new Set(),
  filter: "",
  here: null,      // the group at the top of the window
};

export const doc = () => app.docs[app.kind];
export const selected = () => (app.selected ? doc().find(app.selected) : null);
export const unsaved = () => Object.values(app.docs).filter((d) => d.changes().count);

const listeners = [];
export const onChange = (fn) => listeners.push(fn);

// why: "load", "edit", "history", "select", "side", "mark", "filter", "saved" or "here".
export function changed(why, detail = {}) {
  listeners.forEach((fn) => fn(why, detail));
}

export function edit(key, fn) {
  dropUndo();
  doc().change(key, fn);
  changed("edit");
}

// The other file in front. The dashboard opens on the one it showed last.
function turnTo(kind) {
  if (kind === app.kind) return false;
  leave();
  Object.assign(app, { kind, selected: null });
  if (app.dashboard) keep("hg-side", kind);
  return true;
}

// On the dashboard: services, or bookmarks.
export function showSide(kind) {
  dropUndo();
  if (turnTo(kind)) changed("side");
}

// A change to one of the files from somewhere that shows both.
export function editFile(kind, fn) {
  turnTo(kind);
  edit(null, fn);
}

export function undo() { travel("undo"); }
export function redo() { travel("redo"); }
function travel(way) {
  dropUndo();
  const step = doc()[way]();
  if (!step) return;
  if (step.crossing) follow(step.crossing, doc(), Object.values(app.docs).find((d) => d !== doc()));
  if (!selected()) app.selected = null;
  changed("history");
}

// focus: put the cursor in the name, for something just added.
export function select(id, { focus = false } = {}) {
  if (id !== app.selected) leave();
  app.selected = id;
  changed("select", { focus });
}

// From the dashboard, where both kinds are.
export function editItem(kind, id) {
  turnTo(kind);
  select(id);
}

// Something added and then left without a word in it was never wanted.
function leave() {
  const was = selected();
  if (!was || was.item.name || Object.keys(was.item.config || {}).length) return;
  const d = doc();
  if (d.lastKey === `new:${was.item.id}`) {
    d.undo();
    d.future = [];
  } else {
    d.change(null, () => was.group.items.splice(was.index, 1));
  }
}

export const DASHBOARDS = ["dashboard"];
export const placeOf = () => (app.dashboard ? "dashboard" : app.kind);

// place: "dashboard", "services" or "bookmarks".
export function show(place, { push = true } = {}) {
  const dashboard = DASHBOARDS.includes(place);
  if (place === placeOf()) return;
  const swaps = dashboard !== app.dashboard;
  leave();
  dropUndo();
  Object.assign(app, { kind: dashboard ? app.kind : place, dashboard, selected: null, filter: "", here: null });
  if (push) history.pushState({ place }, "", `/?view=${place}`);
  keep("hg-place", place);
  if (dashboard) keep("hg-side", app.kind);
  const draw = () => {
    document.getElementById("main").scrollTo(0, 0);
    changed("load");
  };
  if (swaps) glide(draw); else draw();
}

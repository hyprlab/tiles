/* Picking out several items to move or delete together: Ctrl+click one after
 * another, Shift+click up to one, or Select in the bar and then a plain click.
 * The panel is for one, so it and this take turns. */
import { $$ } from "./dom.js";
import { app, changed, doc, onChange, select } from "./store.js";

let anchor = null;   // where Shift+click starts from
let kind = null;     // the file they are in

const shown = () => $$("#board .tile:not([hidden])").map((tile) => tile.dataset.iid);

// In the order they have in the file, whatever order they were picked in.
export const markedIds = () => doc().groups.flatMap((group) => group.items.map((item) => item.id)).filter((id) => app.marked.has(id));

// What an action on this one is for: all of the marked, if it is one of them.
export const withMarked = (id) => (app.marked.has(id) ? markedIds() : [id]);

// The one open in the panel is the first of them.
function begin() {
  if (app.marking) return;
  const was = app.selected;
  if (was) select(null);
  Object.assign(app, { marking: true, marked: new Set() });
  kind = app.kind;
  anchor = was && doc().find(was) ? was : null;
  if (anchor) app.marked.add(anchor);
}

function drop() {
  Object.assign(app, { marking: false, marked: new Set() });
  anchor = null;
}

export function startMarking() {
  begin();
  changed("mark");
}
export function stopMarking() {
  if (!app.marking) return;
  drop();
  changed("mark");
}

export function toggleMark(id) {
  const wasOpen = app.selected === id;
  begin();
  if (app.marked.has(id) && !wasOpen) app.marked.delete(id);
  else app.marked.add(id);
  anchor = id;
  if (!app.marked.size) drop();
  changed("mark");
}

function markThrough(id) {
  begin();
  const ids = shown();
  const ends = [ids.indexOf(anchor), ids.indexOf(id)].map((at) => (at < 0 ? ids.indexOf(id) : at)).sort((a, b) => a - b);
  ids.slice(ends[0], ends[1] + 1).forEach((each) => app.marked.add(each));
  anchor = id;
  changed("mark");
}

// All the search has left on the page.
export function markAll() {
  if (!shown().length) return;
  begin();
  shown().forEach((id) => app.marked.add(id));
  changed("mark");
}

// Whether a click on an item was for this, and not for opening it.
export function markClick(id, e) {
  if (e.shiftKey) markThrough(id);
  else if (e.ctrlKey || e.metaKey || app.marking) toggleMark(id);
  else return false;
  return true;
}

// Before anything draws them: what is gone is no longer one of them.
onChange(() => {
  if (!app.marking) return;
  const before = app.marked.size;
  app.marked = new Set(markedIds());
  if (app.selected || app.dashboard || app.kind !== kind || (before && !app.marked.size)) drop();
});

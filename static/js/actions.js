/* Everything that can be done to the items and their groups. Nothing asks
 * "are you sure?": it can all be undone, and nothing is written until Save. */
import { plural } from "./dom.js";
import { newId } from "./doc.js";
import { markDraft } from "./drafts.js";
import { app, doc, edit, select, selected, undo } from "./store.js";
import { toast } from "./toast.js";

const offerUndo = (message) => toast(message, { action: "Undo", run: undo });

// ————— Items —————

// With no group named, the one in view; with no groups at all, a first one.
export function addItem(gid = app.here, name = "") {
  const d = doc();
  const item = { id: newId(), name, config: {} };
  const home = d.homes().find((g) => g.id === gid) || d.homes()[0];
  edit(`new:${item.id}`, (groups) => {
    if (home) home.items.push(item);
    else groups.push({ id: newId(), name: `My ${d.cfg.items}`, items: [item] });
  });
  // What it is to be is written in the panel, and saved from there.
  markDraft(item.id);
  select(item.id, { focus: true });
}

export function duplicateItem(id = app.selected) {
  const at = doc().find(id);
  if (!at) return;
  const { extra: _, ...copied } = structuredClone(at.item);
  const copy = { ...copied, id: newId(), name: copyName(at) };
  edit(null, () => at.group.items.splice(at.index + 1, 0, copy));
  select(copy.id, { focus: true });
}

// Homepage tells services apart by name, so a copy needs one of its own.
function copyName({ group, item }) {
  const taken = new Set(group.items.map((x) => x.name));
  const base = (item.name || "Untitled").replace(/ \(copy(?: \d+)?\)$/, "");
  let name = `${base} (copy)`;
  for (let n = 2; taken.has(name); n++) name = `${base} (copy ${n})`;
  return name;
}

// Returns the one beside it, to go on from.
export function deleteItem(id = app.selected) {
  const at = doc().find(id);
  if (!at) return;
  const next = at.group.items[at.index + 1] || at.group.items[at.index - 1];
  deleteItems([id]);
  return next && next.id;
}

const without = (items, ids) => items.filter((item) => !ids.includes(item.id));

export function deleteItems(ids) {
  const gone = ids.map((id) => doc().find(id)).filter(Boolean);
  if (!gone.length) return;
  const wasSelected = ids.includes(app.selected);
  if (wasSelected) app.selected = null;
  edit(null, () => gone.forEach(({ group }) => { group.items = without(group.items, ids); }));
  if (wasSelected) select(null);
  offerUndo(`Deleted ${gone.length > 1 ? plural(gone.length, doc().cfg.item) : gone[0].item.name || "it"}`);
}

// index: where among the items of that group that aren't moving. Returns whether
// any went anywhere.
export function moveItems(ids, gid, index = Infinity) {
  const going = ids.map((id) => doc().find(id)).filter(Boolean);
  const to = doc().group(gid);
  if (!going.length || !to) return false;
  const items = without(to.items, ids);
  items.splice(index, 0, ...going.map(({ item }) => item));
  if (items.length === to.items.length && items.every((item, i) => item === to.items[i])) return false;
  edit(null, () => {
    going.forEach(({ group }) => { group.items = without(group.items, ids); });
    to.items = items;
  });
  return true;
}
export const moveItem = (id, gid, index) => moveItems([id], gid, index);

export function nudgeItem(way) {
  const at = selected();
  if (!at) return;
  if (way === "ArrowUp" || way === "ArrowDown") {
    const to = at.index + (way === "ArrowUp" ? -1 : 1);
    if (to >= 0 && to < at.group.items.length) moveItem(at.item.id, at.group.id, to);
    return;
  }
  const homes = doc().homes();
  const next = homes[homes.indexOf(at.group) + (way === "ArrowLeft" ? -1 : 1)];
  if (next) moveItem(at.item.id, next.id, at.index);
}

// ————— Groups —————

export function addGroup() {
  const group = { id: newId(), name: "", items: [] };
  edit(`newgroup:${group.id}`, (groups) => groups.push(group));
  return group.id;
}

export function deleteGroup(id) {
  const d = doc();
  const group = d.group(id);
  if (group.items.some((item) => item.id === app.selected)) select(null);
  edit(null, (groups) => groups.splice(groups.indexOf(group), 1));
  const n = group.items.length;
  offerUndo(`Deleted ${group.name || `a ${d.cfg.group}`}${n ? ` and its ${plural(n, d.cfg.item)}` : ""}`);
}

export function moveGroup(id, index) {
  const groups = doc().groups;
  const at = groups.findIndex((g) => g.id === id);
  if (at < 0 || index === at || index < 0 || index >= groups.length) return;
  edit(null, () => groups.splice(index, 0, ...groups.splice(at, 1)));
}

export function sortGroup(id, way) {
  const group = doc().group(id);
  const order = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
  edit(null, () => group.items.sort((a, b) => way * order.compare(a.name, b.name)));
}

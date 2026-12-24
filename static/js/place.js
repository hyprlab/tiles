/* Putting something found in a group of services.yaml, or saying in the panel
 * that a service not saved yet is something found. The server says what an entry
 * made from it is to be (its name, address and icon); the page adds it like any
 * other edit, undone with Undo, and once it is saved in the file the server is
 * told which entry it is, and keeps it up to date from then on as chosen. */
import { api } from "./api.js";
import { newId } from "./doc.js";
import { lookForWaiting } from "./restart.js";
import { app, editFile, onChange } from "./store.js";

// item id -> { key, keep, notify, found }: to be told once saved. found: what it
// is, as the server lists it, once known.
const waiting = new Map();
const listeners = [];

// The groups an entry can be put in: services.yaml's own, not one kept as it was written.
export const groups = () => app.docs.services.groups.filter((group) => group.type !== "raw");

// The item of services.yaml at { group, name }, as the page has it now; the first
// by that name anywhere if its group has none.
export function itemOf(where) {
  const named = (group) => group.items.find((each) => each.name === where.name);
  const group = groups().find((each) => each.name === where.group && named(each)) || groups().find(named);
  return group ? named(group) : null;
}

const link = (key, found = null) => ({ key, keep: true, notify: true, found });

// What an entry made from it would be: { name, config }. An icon only the app itself
// has is copied to Homepage's icons, which it shows after a restart.
export async function madeFrom(key, choice = {}) {
  const made = await api("/api/dynamic/place", { body: { key, ...choice } });
  if ((made.config.icon || "").startsWith("/icons/")) lookForWaiting();
  return made;
}

// Resolves to the new item, in the group with this id: at `at` among its items,
// else at its end, so at its foot on the dashboard.
export async function placeFound(key, gid, at) {
  const made = await madeFrom(key);
  const item = { id: newId(), name: made.name, config: made.config };
  editFile("services", () => {
    const { items } = app.docs.services.group(gid);
    items.splice(at ?? items.length, 0, item);
  });
  waiting.set(item.id, link(key));
  return item;
}

// ————— A service not saved yet, matched in the panel —————

// What the item with this id is to be once saved, while it is still in the page.
export const matchOf = (id) => (app.docs.services.find(id) && waiting.get(id)) || null;

// What was found is another service's now, not that of one waiting to be saved.
export function release(key) {
  [...waiting].filter(([, each]) => each.key === key).forEach(([id]) => waiting.delete(id));
}

// It is this, found; or, with null, nothing.
export function matchTo(id, found) {
  if (found) release(found.key);
  if (found) waiting.set(id, link(found.key, found));
  else waiting.delete(id);
}

// Follow it when it moves (keep), and Notifications (notify).
export function chooseFor(id, change) {
  const match = waiting.get(id);
  if (match) Object.assign(match, change);
}

// The found keys whose entries are still among the groups, saved or not, each with
// the service it is.
export const placedItems = () => new Map([...waiting].map(([id, { key }]) => [key, app.docs.services.find(id)]).filter(([, at]) => at));

// After each save, once the server knows what is in the file now.
export const onLinked = (fn) => listeners.push(fn);

// The key the server has for the item with this id, as it is written now: the
// nth of its name in its group is the nth the server lists there.
function entryKey(entries, id) {
  const at = app.docs.services.find(id);
  if (!at) return null;
  const nth = at.group.items.filter((each) => each.name === at.item.name).indexOf(at.item);
  const rows = entries.filter((row) => row.group === at.group.name && row.name === at.item.name);
  return rows[nth] ? rows[nth].key : null;
}

// The other way round: the item an entry the server lists is, as the page has it now.
export function itemFor(entries, entry) {
  const alike = (each) => each.group === entry.group && each.name === entry.name;
  const nth = entries.filter(alike).findIndex((row) => row.key === entry.key);
  return groups().filter((group) => group.name === entry.group)
    .flatMap((group) => group.items.filter((each) => each.name === entry.name))[nth] || null;
}

// What was saved is what was found. What was undone first is never told.
async function linkSaved() {
  const d = app.docs.services;
  const unsaved = d.changes().items;
  const written = [...waiting].filter(([id]) => d.find(id) && !unsaved.has(id));
  written.forEach(([id]) => waiting.delete(id));
  const { entries } = written.length ? await api("/api/dynamic").catch(() => ({ entries: [] })) : { entries: [] };
  await Promise.all(written.map(([id, { key, keep, notify }]) => {
    const entry = entryKey(entries, id);
    return entry && api("/api/dynamic/placed", { body: { entry, key, keep, notify } }).catch(() => null);
  }));
  listeners.forEach((fn) => fn());
}

onChange((why) => { if (why === "saved") linkSaved(); });

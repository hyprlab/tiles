/* Putting something found in a group of services.yaml. The server says what the
 * entry is to be (its name, address and icon); the page adds it like any other
 * edit, undone with Undo, and once it is saved in the file the server is told,
 * and keeps it up to date from then on. */
import { api } from "./api.js";
import { newId } from "./doc.js";
import { app, editFile, onChange } from "./store.js";

const waiting = new Map();   // item id -> { key, entry }: put in a group, told once saved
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

// Resolves to the new item, in the group with this id: at `at` among its items,
// else at its end, so at its foot on the dashboard.
export async function placeFound(key, gid, at) {
  const made = await api("/api/dynamic/place", { body: { key } });
  const item = { id: newId(), name: made.name, config: made.config };
  editFile("services", () => {
    const { items } = app.docs.services.group(gid);
    items.splice(at ?? items.length, 0, item);
  });
  waiting.set(item.id, { key, entry: made.entry });
  return item;
}

// The found keys whose entries are still among the groups, saved or not.
export const placedKeys = () => new Set([...waiting].filter(([id]) => app.docs.services.find(id)).map(([, link]) => link.key));

// After each save, once the server knows what is in the file now.
export const onLinked = (fn) => listeners.push(fn);

// What was saved is what was found. What was undone first is never told.
async function linkSaved() {
  const d = app.docs.services;
  const unsaved = d.changes().items;
  const written = [...waiting].filter(([id]) => d.find(id) && !unsaved.has(id));
  written.forEach(([id]) => waiting.delete(id));
  await Promise.all(written.map(([, body]) => api("/api/dynamic/placed", { body }).catch(() => null)));
  listeners.forEach((fn) => fn());
}

onChange((why) => { if (why === "saved") linkSaved(); });

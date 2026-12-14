/* Putting something found in a group of services.yaml. The server says what the
 * entry is to be (its name, address and icon) and keeps it up to date from then
 * on; the page adds it like any other edit, saved by itself and undone with Undo. */
import { api } from "./api.js";
import { newId } from "./doc.js";
import { app, editFile } from "./store.js";

// The groups an entry can be put in: services.yaml's own, not one kept as it was written.
export const groups = () => app.docs.services.groups.filter((group) => group.type !== "raw");

// Resolves to the new item, in the group with this id, at this place in it.
export async function placeFound(key, gid, index = Infinity) {
  const made = await api("/api/dynamic/place", { body: { key } });
  const item = { id: newId(), name: made.name, config: made.config };
  editFile("services", () => {
    const group = app.docs.services.group(gid);
    group.items.splice(Math.min(index, group.items.length), 0, item);
  });
  return item;
}

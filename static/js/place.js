/* Putting something found in a group of services.yaml. The server says what the
 * entry is to be (its name, address and icon) and keeps it up to date from then
 * on; the page adds it like any other edit, saved by itself and undone with Undo. */
import { api } from "./api.js";
import { newId } from "./doc.js";
import { app, editFile } from "./store.js";

// The groups an entry can be put in: services.yaml's own, not one kept as it was written.
export const groups = () => app.docs.services.groups.filter((group) => group.type !== "raw");

// Resolves to the new item, at the end of the group with this id: what is new to a
// group is at its foot on the dashboard.
export async function placeFound(key, gid) {
  const made = await api("/api/dynamic/place", { body: { key } });
  const item = { id: newId(), name: made.name, config: made.config };
  editFile("services", () => {
    app.docs.services.group(gid).items.push(item);
  });
  return item;
}

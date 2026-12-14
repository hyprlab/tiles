/* Putting something found in a group of services.yaml. The server says what the
 * entry is to be (its name, address and icon); the page adds it like any other
 * edit, undone with Undo, and once it is in the file the server keeps it up to
 * date (setup-commit.js waits for the setup's Done to say so). */
import { api } from "./api.js";
import { newId } from "./doc.js";
import { app, editFile } from "./store.js";

// The groups an entry can be put in: services.yaml's own, not one kept as it was written.
export const groups = () => app.docs.services.groups.filter((group) => group.type !== "raw");

// Resolves to the new item, at the end of the group with this id, and { key, entry }
// to tell the server once it is written: what is new to a group is at its foot
// on the dashboard. kept: written by itself in a moment, so told at once.
export async function placeFound(key, gid, { kept = true } = {}) {
  const made = await api("/api/dynamic/place", { body: { key } });
  const item = { id: newId(), name: made.name, config: made.config };
  editFile("services", () => {
    app.docs.services.group(gid).items.push(item);
  });
  const link = { key, entry: made.entry };
  if (kept) await api("/api/dynamic/placed", { body: link });
  return { item, link };
}

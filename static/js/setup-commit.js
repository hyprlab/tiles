/* The setup's changes to services.yaml wait for its Done: nothing is written while
 * it is open, Done asks before writing them, and closing it without that asks
 * whether to let them go. What was found and put in a group is kept up to date
 * once it is in the file. */
import { api } from "./api.js";
import { plural } from "./dom.js";
import { commitDraft, docOf, draftIds } from "./drafts.js";
import { problemWith } from "./inspector.js";
import { pauseSaving, save } from "./save.js";
import { app, changed } from "./store.js";
import { toast } from "./toast.js";
import { ask } from "./windows.js";

const placed = new Map();   // item id -> { key, entry }: put in a group, kept once written
let before = 0;             // how far back Undo went when the setup opened

const services = () => app.docs.services;
export const pending = () => services().changes().count;

// From when the setup opens until it closes. What waited from before goes first.
export async function holdChanges() {
  await save();
  placed.clear();
  before = services().past.length;
  pauseSaving(true);
}

export function letChangesGo() {
  pauseSaving(false);
}

export function placedAs(id, link) {
  placed.set(id, link);
}

// The found keys whose entries are still among the groups, written or not.
export const placedKeys = () => new Set([...placed].filter(([id]) => services().find(id)).map(([, link]) => link.key));

async function keepPlaced() {
  const written = [...placed].filter(([id]) => services().find(id));
  placed.clear();
  await Promise.all(written.map(([, body]) => api("/api/dynamic/placed", { body }).catch(() => null)));
}

// What the panel changed in the setup is kept with the rest, unless Homepage
// would refuse it: that stays unwritten, and Done says what is in the way.
function keepDrafts() {
  for (const id of draftIds()) {
    const d = docOf(id);
    if (!problemWith(d.find(id).item, d.cfg)) commitDraft(id);
  }
}

// Done: resolves to whether the setup may close, with everything written.
export async function commit() {
  keepDrafts();
  const count = pending();
  if (!count) return true;
  const yes = await ask({
    title: "Write your changes to services.yaml?",
    text: `${plural(count, "change")} will be written to services.yaml. A backup is kept in Settings > Backups.`,
    action: "Write changes", other: "Keep editing",
  });
  if (!yes) return false;
  pauseSaving(false);
  await save();
  pauseSaving(true);
  if (pending()) {
    toast("Not everything could be written to services.yaml. Close the setup to see what is in the way.", { error: true });
    return false;
  }
  await keepPlaced();
  changed("saved");
  return true;
}

// Closing without Done: resolves to whether it may close, with the file as it was.
export async function discard() {
  const count = pending();
  if (!count) return true;
  const yes = await ask({
    title: "Discard your changes?",
    text: `${plural(count, "change")} to services.yaml ${count === 1 ? "hasn't" : "haven't"} been written. Discarding them leaves the file as it is.`,
    action: "Discard", other: "Keep editing", danger: true,
  });
  if (!yes) return false;
  // Undo can't bring back what was let go.
  const d = services();
  d.groups = structuredClone(d.saved);
  d.past.length = Math.min(before, d.past.length);
  d.future = [];
  d.touch();
  placed.clear();
  changed("load");
  return true;
}

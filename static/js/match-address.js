/* A service just matched by hand to something found at another address than
 * services.yaml has for it: whether to update its address, its ping or both. What is
 * updated is an edit like any other: Undo takes it back, and on a service with
 * changes waiting in the panel, or not saved yet, it waits for Save with them. */
import { api } from "./api.js";
import { app, changed } from "./store.js";
import { dropUndo, toastError } from "./toast.js";
import { ask } from "./windows.js";

const FIELDS = [["href", "address"], ["ping", "ping"]];

const itemWith = (id) => (app.docs.services.find(id) || {}).item;

function question(item, found, change) {
  const moves = FIELDS.filter(([key]) => change[key])
    .map(([key, called]) => `The ${called} would change from ${item.config[key]} to ${change[key]}.`);
  return ask({
    title: `Update the address of ${item.name || "this service"}?`,
    text: [`${found.name} was found at a different address.`, ...moves].join(" "),
    action: "Update", other: "Leave it",
  });
}

// id: of the item in services.yaml, as the page has it. Resolves once it is answered,
// or at once when there is nothing to ask.
export async function offerAddress(id, found) {
  const item = itemWith(id);
  if (!item || !item.config) return;
  const { href = "", ping = "" } = item.config;
  try {
    const { change } = await api("/api/dynamic/differs", { body: { key: found.key, href, ping } });
    if (!Object.keys(change).length || !(await question(item, found, change)) || !itemWith(id)) return;
    dropUndo();
    // Whichever of the two files is in front, which stays there.
    app.docs.services.change(null, () => Object.assign(itemWith(id).config, change));
    changed("history");   // the panel's fields show it
  } catch (err) {
    toastError(err);
  }
}

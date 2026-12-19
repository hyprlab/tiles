/* A service about to be matched by hand to something found at another address than
 * services.yaml has for it. Before anything is done, the menu it was picked from shows
 * what would change, as it is and as it would be, and asks whether to update the
 * address with the match, leave it, or not match at all. What is updated is an edit
 * like any other: Undo takes it back, and on a service with changes waiting in the
 * panel, or not saved yet, it waits for Save with them. */
import { api } from "./api.js";
import { h } from "./dom.js";
import { app, changed } from "./store.js";
import { dropUndo } from "./toast.js";

const LABELS = { name: "Name", href: "Address", ping: "Ping", icon: "Icon", description: "Description" };

const itemWith = (id) => (app.docs.services.find(id) || {}).item;

// Each that isn't as it was: what it is called, what it was, what it becomes.
const listing = (was, becomes) => h("dl", { class: "menu-changes" },
  Object.entries(LABELS).filter(([key]) => (becomes[key] || "") !== (was[key] || "")).flatMap(([key, label]) => [
    h("dt", {}, label),
    h("dd", {}, was[key] ? h("del", {}, was[key]) : h("span", {}, "Empty"), h("ins", {}, becomes[key])),
  ]));

// What a menu (menu.js) has of an entry that matches the item with this id to what was
// found: run(change, made) does it, with what to update then (updateAddress), {} for
// nothing. fill: for a service not saved yet, resolves to what it would be made with,
// { name, config }, of which it takes what it left empty.
export function matching(id, found, run, fill = () => null) {
  let made = null;

  async function check() {
    made = await fill();
    const item = itemWith(id);
    if (!item || !item.config) return null;
    const { href = "", ping = "" } = item.config;
    const { change } = await api("/api/dynamic/differs", { body: { key: found.key, href, ping } });
    if (!Object.keys(change).length) return null;
    const filled = made ? { name: item.name.trim() || made.name, ...made.config, ...item.config } : { name: item.name, ...item.config };
    return {
      title: "Update the address?",
      note: [h("p", {}, `${found.name} was found at a different address than ${item.name || "this service"} has.`),
        listing({ name: item.name, ...item.config }, { ...filled, ...change })],
      entries: [
        { label: "Match and update the address", run: () => run(change, made) },
        { label: "Match and leave the address", run: () => run({}, made) },
        null,
        { label: "Cancel match", run: () => {} },
      ],
    };
  }

  return { check, run: () => run({}, made) };
}

export function updateAddress(id, change) {
  if (!Object.keys(change).length || !itemWith(id)) return;
  dropUndo();
  // Whichever of the two files is in front, which stays there.
  app.docs.services.change(null, () => Object.assign(itemWith(id).config, change));
  changed("history");   // the panel's fields show it
}

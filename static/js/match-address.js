/* A service about to be matched by hand to something found at another address than
 * services.yaml has for it, or whose match, or another service's, that would change.
 * Before anything is done, the menu it was picked from shows
 * what would change, as it is and as it would be, and asks whether to update the
 * address with the match, leave it, or not match at all: one question for both. What is updated is an edit
 * like any other: Undo takes it back, and on a service with changes waiting in the
 * panel, or not saved yet, it waits for Save with them. */
import { api } from "./api.js";
import { h } from "./dom.js";
import { calledOf, whereIs } from "./found.js";
import { openMenu } from "./menu.js";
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

// The services whose match changes, each with what it is and what it would be; null
// when nothing was matched before.
function matchListing({ item, group }, found, before, owner) {
  if (!before && !owner) return null;
  const service = item.name.trim() ? `${item.name}, in ${group.name}` : "This service";
  // With its machine: two of them may run containers of one name.
  const said = (thing) => (thing ? `${calledOf(thing)}, ${whereIs(thing)}` : "Not matched");
  const row = (name, was, now) => [h("dt", {}, name), h("dd", {}, h(was ? "del" : "span", {}, said(was)), h("ins", {}, said(now)))];
  return h("dl", { class: "menu-changes" }, row(service, before, found), owner ? row(`${owner.name}, in ${owner.group}`, found, null) : []);
}

// What of an item's address isn't where this was found, as it would be; null for nothing.
async function changeOf({ config: { href = "", ping = "" } }, found) {
  const { change } = await api("/api/dynamic/differs", { body: { key: found.key, href, ping } });
  return Object.keys(change).length ? change : null;
}

// made: what fills in what the item leaves empty, for one not saved yet.
function addressNote(item, found, made, change) {
  const filled = made ? { name: item.name.trim() || made.name, ...made.config, ...item.config } : { name: item.name, ...item.config };
  return [h("p", {}, `${found.name} was found at a different address than ${item.name || "this service"} has.`),
    listing({ name: item.name, ...item.config }, { ...filled, ...change })];
}

// What is asked, of a match that is new (rematch null) or changes one there is, and of
// an address that would change with it or not.
function question(rematch, address, run) {
  const verb = rematch ? "Change the match" : "Match";
  return {
    title: rematch ? "Change the match?" : "Update the address?",
    note: [rematch, address].flat(),
    entries: [
      ...(address ? [{ label: `${verb} and update the address`, run: () => run(true) }, { label: `${verb} and leave the address`, run: () => run(false) }]
        : [{ label: verb, run: () => run(false) }]),
      null,
      { label: rematch ? "Cancel" : "Cancel match", run: () => {} },
    ],
  };
}

// What a menu (menu.js) has of an entry that matches the item with this id to what was
// found: run(change, made) does it, with what to update then (updateAddress), {} for
// nothing. before: what the service is matched to now; owner: the service what was
// found is matched to now, { name, group }; with either, it is asked first. fill: for a
// service not saved yet, resolves to what it would be made with, { name, config }, of
// which it takes what it left empty.
export function matching(id, found, run, { fill = () => null, before = null, owner = null } = {}) {
  let made = null;

  async function check() {
    made = await fill();
    const at = app.docs.services.find(id);
    if (!at || !at.item.config) return null;
    const { item } = at;
    const change = await changeOf(item, found);
    const rematch = matchListing(at, found, before, owner);
    const address = change && addressNote(item, found, made, change);
    return rematch || address ? question(rematch, address, (update) => run(update ? change : {}, made)) : null;
  }

  return { check, run: () => run({}, made) };
}

// Asked before the item with this id is matched to nothing: found is what it is now, run
// does it.
export function askRemoval(anchor, id, found, run) {
  const at = app.docs.services.find(id);
  if (!at) return;
  openMenu(anchor, [{ label: "Remove match", run }, null, { label: "Cancel", run: () => {} }], {
    align: "start", heading: "Remove the match?",
    note: matchListing(at, null, found, null),
  });
}

export function updateAddress(id, change) {
  if (!Object.keys(change).length || !itemWith(id)) return;
  dropUndo();
  // Whichever of the two files is in front, which stays there.
  app.docs.services.change(null, () => Object.assign(itemWith(id).config, change));
  changed("history");   // the panel's fields show it
}

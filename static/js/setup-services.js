/* The setup's second step, "Your services": services.yaml's groups, each with its
 * entries, beside what was found on the machines and their networks that no entry
 * is. Something found is dragged into a group to become an entry there, and
 * entries are moved between groups the same way. Each is an edit of the file like
 * any other, undone with Undo, and written when Done says so (setup-commit.js).
 * Nothing goes anywhere by itself. */
import { $, h, plural, setChildren, setText } from "./dom.js";
import { newId } from "./doc.js";
import { settleClick, sortable } from "./drag.js";
import { isPlain } from "./kinds.js";
import { matchMenu } from "./match.js";
import { openMenu } from "./menu.js";
import { groups, placeFound } from "./place.js";
import { chip, forgetChips } from "./setup-chips.js";
import { pending, placedAs, placedKeys } from "./setup-commit.js";
import { data, loadSetup, onData, send } from "./setup-data.js";
import { editHere } from "./setup-edit.js";
import { inView, isHidden, onShow } from "./setup-offer.js";
import { app, editFile, onChange, undo } from "./store.js";
import { toast, toastError } from "./toast.js";

const cards = new Map();     // group id -> its card
export const things = new Map();   // chip id -> what it is, for its menu and setup-peek.js
const asking = new Set();    // found keys being put in a group, until the server has said how
let showing = false;

const rowOf = (group, item) => data.entries.find((each) => each.group === group.name && each.name === item.name) || null;

function entryThing(group, item) {
  const row = rowOf(group, item);
  const fixed = !isPlain(item);
  return {
    id: `i:${item.id}`, data: { iid: item.id }, name: item.name, icon: fixed ? "" : item.config.icon || "",
    state: row && row.state, linked: !!(row && row.found), fixed, group, item, row,
    hint: fixed ? "A group inside a group, which is changed in the file." : "Drag it to another group, or click it for more.",
  };
}

const foundThing = (found) => ({
  id: `f:${found.key}`, data: { key: found.key }, name: found.name, icon: found.icon, state: found.state, found,
  hint: "Drag it into a group to add it there, or click it for more.",
});

function chipOf(thing) {
  things.set(thing.id, thing);
  return chip(thing, (el) => menuFor(el, things.get(el.dataset.id)));
}

// ————— What is done —————

async function place(key, gid) {
  asking.add(key);
  draw();
  try {
    const { item, link } = await placeFound(key, gid, { kept: false });
    placedAs(item.id, link);
    toast(`Added ${item.name} to ${app.docs.services.group(gid).name}`, { action: "Undo", run: undo });
  } catch (err) {
    toastError(err);
  }
  asking.delete(key);
  draw();
}

// To the end of another group: what is new to a group goes at its foot on the dashboard.
function moveTo(id, gid) {
  const d = app.docs.services;
  const at = d.find(id);
  const to = d.group(gid);
  if (!at || !to || at.group === to) return false;
  editFile("services", () => {
    at.group.items.splice(at.index, 1);
    to.items.push(at.item);
  });
  return true;
}

// The group let go over: the one whose entries it was dropped among, or whose name.
function groupUnder(e) {
  if (e.to !== e.from) return e.to.dataset.gid;
  const at = e.originalEvent && (e.originalEvent.changedTouches ? e.originalEvent.changedTouches[0] : e.originalEvent);
  const under = at && document.elementFromPoint(at.clientX, at.clientY);
  const card = under && under.closest(".setup-section");
  return card ? card.dataset.gid : undefined;
}

function dropped(e) {
  const { item } = e;
  const gid = groupUnder(e);
  settleClick();
  if (gid && item.dataset.key) place(item.dataset.key, gid);
  else if (!gid || !moveTo(item.dataset.iid, gid)) draw();
}

const ignore = (key, ignored) => send("/api/dynamic/ignore", { body: { key, ignored } });

// What it is: kept up to date with it, or not; not that at all; or, for one that
// is nothing found, what it is after all (match.js).
function tracking(el, row) {
  if (!row) return [];
  if (!row.found) return [{ label: "Match to…", run: () => matchMenu(el, row) }, null];
  return [
    { label: row.keep ? "Stop keeping it up to date" : "Keep it up to date", run: () => send("/api/dynamic/keep", { body: { entry: row.key, keep: !row.keep } }) },
    { label: `It isn't ${row.found.name}`, run: () => send("/api/dynamic/unlink", { body: { entry: row.key } }) },
    null,
  ];
}

// Under the chip, from its left edge.
function menuFor(el, thing) {
  if (thing.found && thing.found.ignored) {
    ignore(thing.found.key, false);
    return;
  }
  if (thing.found) {
    const into = groups().map((group) => ({ label: `Add to ${group.name || "an untitled group"}`, run: () => place(thing.found.key, group.id) }));
    openMenu(el, [...into, null, { label: "Ignore it", run: () => ignore(thing.found.key, true) }], { align: "start" });
    return;
  }
  const edit = { label: "Edit it", icon: "edit", run: () => editHere(thing.item), disabled: thing.fixed };
  openMenu(el, [...tracking(el, thing.row), edit], { align: "start" });
}

function addGroup() {
  const group = { id: newId(), name: "New group", items: [] };
  editFile("services", (all) => all.push(group));
  requestAnimationFrame(() => { const name = $(".input", cards.get(group.id)); name.focus(); name.select(); });
}

function rename(gid, name) {
  const group = app.docs.services.group(gid);
  if (group && name.trim() && name.trim() !== group.name) editFile("services", () => { group.name = name.trim(); });
}

// ————— What it shows —————

// A group's entries are listed by name, so where in it something is let go says nothing.
const LANDS = { group: { name: "services", pull: true, put: true }, sort: false, draggable: ".app-chip:not(.is-fixed)", fallbackOnBody: false, ghostClass: "is-landing", animation: 180, onEnd: dropped };
const FROM = { ...LANDS, group: { name: "services", pull: true, put: false }, sort: false, draggable: ".app-chip" };

function card(group) {
  let el = cards.get(group.id);
  if (!el) {
    const list = h("div", { class: "chips chips--section", dataset: { gid: group.id } });
    const name = h("input", { class: "input", "aria-label": "Group name", maxlength: 80, onchange: (e) => rename(group.id, e.target.value) });
    el = h("div", { class: "setup-section", dataset: { gid: group.id } }, h("div", { class: "setup-section-top" }, name, h("span", { class: "note setup-count" })), list);
    sortable(list, LANDS);
    cards.set(group.id, el);
  }
  const name = $(".input", el);
  if (document.activeElement !== name) name.value = group.name;
  el.dataset.name = group.name;
  setText($(".setup-count", el), String(group.items.length));
  setChildren($(".chips", el), byName(group.items).map((item) => chipOf(entryThing(group, item))));
  return el;
}

const ORDER = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
const byName = (items) => [...items].sort((a, b) => ORDER.compare(a.name || "", b.name || ""));

function matches(found) {
  const text = [found.name, found.where, found.container, found.image, found.href, found.ip].join(" ").toLowerCase();
  return $("#bin-find").value.toLowerCase().split(/\s+/).every((word) => text.includes(word));
}

// What was found, under the machine it is on, or the network.
function byWhere(found) {
  const wheres = [...new Set(found.map((each) => each.where))];
  return wheres.flatMap((where) => [h("h5", { class: "bin-where" }, where || "Elsewhere"), ...found.filter((each) => each.where === where).map((each) => chipOf(foundThing(each)))]);
}

// Of the kind chosen above it (setup-offer.js). Returns, of every kind, how many are
// listed and how many hidden.
function drawBin() {
  const placed = placedKeys();
  const left = data.unplaced.filter((found) => !asking.has(found.key) && !placed.has(found.key));
  const listed = left.filter((found) => !isHidden(found));
  const shown = listed.filter(inView);
  const hidden = left.filter(isHidden).filter(inView);
  const ignored = data.ignored.filter(inView);
  setChildren($("#bin-found"), byWhere(shown.filter(matches)));
  setChildren($("#bin-hidden"), hidden.filter(matches).map((each) => chipOf(foundThing(each))));
  setChildren($("#bin-ignored"), ignored.filter(matches).map((each) => chipOf(foundThing({ ...each, ignored: true }))));
  setText($("#bin-count"), String(shown.length));
  setText($("#bin-hidden-count"), String(hidden.length));
  setText($("#bin-ignored-count"), String(ignored.length));
  $("#bin-hidden-box").hidden = !hidden.length;
  $("#bin-ignored-box").hidden = !ignored.length;
  $("#bin-empty").hidden = shown.length > 0;
  return [listed.length, left.length - listed.length];
}

function draw() {
  if (!showing || !data) return;
  things.clear();
  const all = groups();
  setChildren($("#sort-groups"), all.map(card));
  for (const id of cards.keys()) if (!all.some((group) => group.id === id)) cards.delete(id);
  const [found, hidden] = drawBin();
  forgetChips(new Set(things.keys()));
  const entries = all.reduce((n, group) => n + group.items.length, 0);
  const waiting = pending() ? `. ${plural(pending(), "change")} to write when you press Done` : "";
  setText($("#setup-note"), `${plural(entries, "entry", "entries")} in services.yaml; ${found} found that aren't, and ${hidden} hidden${waiting}`);
}

export function showServices(on) {
  showing = on;
  draw();
}

onData(draw);
onShow(draw);
// What is saved may now be an entry: the server says what is left.
onChange((why) => {
  if (!showing) return;
  if (why === "saved") loadSetup().then(draw).catch(toastError);
  if (["edit", "history", "load"].includes(why)) draw();
});
sortable($("#bin-found"), FROM);
sortable($("#bin-hidden"), FROM);
$("#bin-find").addEventListener("input", draw);
$("#sort-add").addEventListener("click", addGroup);

/* Found services: what was found on the machines and their networks that no entry
 * of services.yaml is, in a panel beside the board while services are edited as
 * tiles or a list. Something found is dragged into a section to become an entry
 * there, or clicked to choose one; like any other edit it is undone with Undo and
 * saved with the rest (place.js). One that is an entry already is matched to it from
 * the same menu, which changes nothing in the file (match.js). Nothing goes anywhere by itself. */
import { $, h, setChildren, setText } from "./dom.js";
import { letGo, lift, settleClick, sortable } from "./drag.js";
import { chip, forgetChips } from "./found-chips.js";
import { data, loadSetup, onData, send } from "./found-data.js";
import { inView, isHidden, onShow } from "./found-kinds.js";
import { hide, peeks } from "./found-peek.js";
import { entryMenu } from "./match.js";
import { openMenu } from "./menu.js";
import { besidePanel, slidePanel } from "./panel.js";
import { groups, onLinked, placedKeys, placeFound } from "./place.js";
import { openSettings } from "./settings.js";
import { claim, side } from "./sides.js";
import { app, onChange, undo } from "./store.js";
import { toast, toastError } from "./toast.js";

const panel = $("#found-panel");
const button = $("#found-open");
const things = new Map();   // chip id -> what was found, for its menu and found-peek.js
const asking = new Set();   // keys being put in a section, until the server has said how

const isOpen = () => panel.classList.contains("is-open");
// Beside services as tiles or a list: not the dashboard, and not bookmarks.
const fits = () => !app.dashboard && app.kind === "services";
const sectionName = (gid) => app.docs.services.group(gid).name || "an untitled section";

// ————— What is done —————

async function place(key, gid, at) {
  asking.add(key);
  draw();
  try {
    const item = await placeFound(key, gid, at);
    toast(`Added ${item.name} to ${sectionName(gid)}`, { action: "Undo", run: undo });
  } catch (err) {
    toastError(err);
  }
  asking.delete(key);
  draw();
}

const ignore = (key, ignored) => send("/api/dynamic/ignore", { body: { key, ignored } });

// The entry it is, picked from a list beside the panel. One that was ignored isn't after.
const match = (el, found) => entryMenu(el, found, besidePanel(panel, el),
  () => (found.ignored ? ignore(found.key, false) : loadSetup().catch(toastError)));

// What can be done with it: the entry it is already, or the sections to add it to, or
// ignoring it. at: the chip, for under it from its left edge; or where the pointer is.
function menuFor(el, at = el) {
  const { found } = things.get(el.dataset.id);
  const into = groups().map((group) => ({ label: `Add to ${group.name || "an untitled section"}`, run: () => place(found.key, group.id) }));
  openMenu(at, [
    { label: "Match to a service…", run: () => match(el, found) },
    null,
    ...(found.ignored ? [{ label: "Offer it again", run: () => ignore(found.key, false) }]
      : [...into, null, { label: "Ignore it", run: () => ignore(found.key, true) }]),
  ], { align: "start" });
}

// One that is ignored is offered again.
function pressed(el) {
  const { found } = things.get(el.dataset.id);
  if (found.ignored) ignore(found.key, false);
  else menuFor(el);
}

// Where it was let go: a section in the sidebar, at its end; or a section on the
// board, where among its entries it was. Taken out of the board again either way:
// the entry made from it takes its place.
function landing({ item, to, from }) {
  const { gid } = letGo();
  const onBoard = to !== from;
  const before = onBoard ? [...to.children].slice(0, [...to.children].indexOf(item)) : [];
  if (onBoard) item.remove();
  if (gid) return { gid };
  return onBoard ? { gid: to.dataset.gid, at: before.filter((el) => el.dataset.iid).length } : null;
}

function dropped(e) {
  settleClick();
  const where = landing(e);
  if (where) place(e.item.dataset.key, where.gid, where.at);
  else draw();
}

// ————— What it shows —————

const thingOf = (found) => ({
  id: `f:${found.key}`, data: { key: found.key }, name: found.name, icon: found.icon, state: found.state, found,
  hint: "Drag it into a section to add it there, or click it for more.",
});

function chipOf(found) {
  const thing = thingOf(found);
  things.set(thing.id, thing);
  return chip(thing, pressed, menuFor);
}

function matches(found) {
  const text = [found.name, found.where, found.container, found.image, found.href, found.ip].join(" ").toLowerCase();
  return $("#bin-find").value.toLowerCase().split(/\s+/).every((word) => text.includes(word));
}

// Under the machine it is on, or the network.
function byWhere(found) {
  const wheres = [...new Set(found.map((each) => each.where))];
  return wheres.flatMap((where) => [h("h5", { class: "bin-where" }, where || "Elsewhere"), ...found.filter((each) => each.where === where).map(chipOf)]);
}

// Of the kind chosen above it (found-kinds.js).
function drawBin() {
  const placed = placedKeys();
  const left = data.unplaced.filter((found) => !asking.has(found.key) && !placed.has(found.key));
  const shown = left.filter((found) => !isHidden(found) && inView(found));
  const hidden = left.filter(isHidden).filter(inView);
  const ignored = data.ignored.filter(inView);
  setChildren($("#bin-found"), byWhere(shown.filter(matches)));
  setChildren($("#bin-hidden"), hidden.filter(matches).map(chipOf));
  setChildren($("#bin-ignored"), ignored.filter(matches).map((each) => chipOf({ ...each, ignored: true })));
  setText($("#bin-count"), String(shown.length));
  setText($("#bin-hidden-count"), String(hidden.length));
  setText($("#bin-ignored-count"), String(ignored.length));
  $("#bin-hidden-box").hidden = !hidden.length;
  $("#bin-ignored-box").hidden = !ignored.length;
  $("#bin-empty").hidden = shown.length > 0;
}

// With no machine yet, the way to one.
function draw() {
  if (!isOpen() || !data) return;
  things.clear();
  const none = !data.machines.length;
  $("#found-start").hidden = !none;
  $("#found-lists").hidden = none;
  if (!none) drawBin();
  forgetChips(new Set(things.keys()));
}

// ————— Open or not —————

// One panel on the right at a time (sides.js): opening this one closes the
// others, and choosing a service to edit closes this one.
function setOpen(open) {
  if (open === isOpen()) return;
  if (open) claim("found");
  slidePanel(panel, open, null);
  button.setAttribute("aria-pressed", String(open));
  if (open) loadSetup().catch(toastError);
  else hide();
}


const CARRIED = {
  group: { name: "items", pull: true, put: false }, sort: false, draggable: ".app-chip", ghostClass: "is-landing",
  // With some of a section hidden by the search, "between these two" has no one meaning.
  onMove: () => !app.filter,
  onStart: () => lift("found"), onEnd: dropped,
};

side("found", () => setOpen(false));
onData(draw);
onShow(draw);
onLinked(() => { if (isOpen()) loadSetup().catch(toastError); });
onChange((why) => {
  if (app.selected && isOpen()) setOpen(false);
  if (why === "load") {
    button.hidden = app.kind !== "services";
    if (!fits()) setOpen(false);
  }
  if (["edit", "history", "load"].includes(why)) draw();
});
peeks(panel, (el) => things.get(el.dataset.id));
sortable($("#bin-found"), CARRIED);
sortable($("#bin-hidden"), CARRIED);
$("#bin-find").addEventListener("input", draw);
button.addEventListener("click", () => setOpen(!isOpen()));
$("#found-close").addEventListener("click", () => setOpen(false));
$("#found-connect").addEventListener("click", () => openSettings("machines"));

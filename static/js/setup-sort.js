/* The setup's second and third steps: the dashboard's two views, each with its
 * sections on the right and, on the left, Unassigned: what none of them takes,
 * which stays off the dashboard. Apps are dragged from one to another, and the
 * sections into their order. A view no one has changed follows what is found.
 * The second step has the apps found on the machines; the third what is only in
 * Homepage's files, which may wait in Unassigned instead of going anywhere by
 * itself. */
import { $, $$, plural, randomHex, setChildren, setText } from "./dom.js";
import { sortable } from "./drag.js";
import { allCards, card, dropsOn, forgetCards, openCard } from "./setup-cards.js";
import { chip, forgetChips } from "./setup-chips.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

export let view = "type";
let only = "found";  // or "homepage"
let sections = [];   // the view's, as they are being changed
let timer = null;

const NAMES = { type: "Type", machine: "Machine" };
const find = (id) => sections.find((each) => each.id === id);
const fromMachine = (found) => found.source === "container";
const listed = () => data.apps.filter((found) => !found.held && fromMachine(found) === (only === "found"));
const placed = (id) => listed().filter((found) => !found.hidden && found.place[view] === id);

// ————— Keeping what is changed —————

// Typing is kept a moment after the last letter; the rest at once.
function keep(soon = false) {
  clearTimeout(timer);
  const run = () => { timer = null; return send("/api/dynamic/sections", { body: { view, sections } }); };
  if (!soon) return run();
  timer = setTimeout(run, 400);
  return null;
}

// Typing still on its way goes first, or it would undo what follows it.
export const flush = () => (timer ? keep() : Promise.resolve());

function change(fn, soon = false) {
  fn();
  draw();
  return keep(soon);
}

const on = {
  redraw: () => draw(),
  rename: (id, name) => change(() => { find(id).name = name; }, true),
  remove: (id) => change(() => sections.splice(sections.indexOf(find(id)), 1)),
  take: (id, value, ticked) => change(() => {
    const takes = find(id).takes;
    find(id).takes = ticked ? [...takes, value] : takes.filter((each) => each !== value);
  }),
  // To a section, to Unassigned, or to Hidden; out of Hidden, it is shown again.
  drop: async (key, target, from) => {
    await flush();
    const body = target === "hidden" ? { key, hidden: true } : { key, place: { [view]: target } };
    if (from === "hidden") body.hidden = false;
    if (!await send("/api/dynamic/apps", { body })) draw();
  },
};

// ————— What it shows —————

function choices() {
  if (view === "type") {
    return { title: "Types included", list: data.categories.map((each) => [each.id, each.name]) };
  }
  const machines = data.machines.map((each) => [each.id, each.name]);
  return { title: "Machines included", list: [...machines, ["none", "Not on a machine"]] };
}

function matches(found) {
  const text = [found.name, found.where, found.container, found.image, found.href].join(" ").toLowerCase();
  return $("#bin-find").value.toLowerCase().split(/\s+/).every((word) => text.includes(word));
}

function drawBin() {
  const waiting = placed("bin");
  const hidden = listed().filter((found) => found.hidden);
  setChildren($("#bin-apps"), waiting.filter(matches).map(chip));
  setChildren($("#bin-hidden"), hidden.filter(matches).map(chip));
  setText($("#bin-count"), String(waiting.length));
  setText($("#bin-hidden-count"), String(hidden.length));
  $("#bin-empty").hidden = waiting.length > 0;
  const kinds = new Set(waiting.map((found) => found.category).filter(Boolean));
  const types = $("#bin-types");
  types.hidden = view !== "type" || !kinds.size;
  setText(types, `Make sections for their ${plural(kinds.size, "type")}`);
}

// In the window's foot: how the view in front stands.
function drawNote() {
  const shown = listed().filter((found) => !found.hidden);
  const waiting = shown.filter((found) => found.place[view] === "bin").length;
  setText($("#setup-note"), `${plural(shown.length - waiting, "app")} on the dashboard, ${waiting} unassigned`);
}

function draw() {
  const offered = choices();
  setChildren($("#sort-sections"), sections.map((section) => card(section, placed(section.id), offered, on)));
  forgetCards(new Set(sections.map((each) => each.id)));
  drawBin();
  drawNote();
}

// Whether what is only in Homepage's files goes to a section by itself.
function drawSwitch() {
  const sorted = data.homepage_sorted;
  $("#sort-homepage").checked = sorted;
  setText($("#sort-homepage-hint"), sorted
    ? "Each goes to a section by its type, and by the machine its address is on. Drag any that land in the wrong place."
    : "Each waits in Unassigned until you drag it into a section.");
}

// What the server has is what is shown, unless something typed is still on its way.
onData(() => {
  if (!timer) sections = structuredClone(data.kept[view]);
  drawSwitch();
  forgetChips();
  draw();
});

// ————— Views, and what is done to one —————

export async function showView(which) {
  await flush();
  view = which;
  $$('input[name="sort-view"]').forEach((radio) => { radio.checked = radio.value === which; });
  sections = structuredClone(data.kept[view]);
  draw();
}

const SAID = {
  found: ["Sort your apps", "The apps found on your machines. The dashboard has two views, and each has its own sections. Drag an app from Unassigned into a section to put it there. What stays in Unassigned is left off the dashboard."],
  homepage: ["Add from Homepage", "The services and bookmarks in your Homepage files that aren't on one of your machines. They go in the same sections."],
};

// which: "found", the apps on the machines, or "homepage", the rest.
export function showOnly(which) {
  only = which;
  setText($("#sort-title"), SAID[which][0]);
  setText($("#sort-text"), SAID[which][1]);
  $("#sort-homepage-box").hidden = which !== "homepage";
  draw();
}

// Back as it was: its sections, and where its apps had been put.
function undoTo(which, before, apps = []) {
  return () => send("/api/dynamic/sections", { body: { view: which, sections: before } })
    .then((done) => done && apps.length && send("/api/dynamic/apps", { body: { apps } }));
}

async function startOver() {
  await flush();
  const which = view;
  const before = structuredClone(sections);
  const apps = data.apps.filter((found) => found.pinned.place && found.pinned.place[which])
    .map((found) => ({ key: found.key, place: { [which]: found.pinned.place[which] } }));
  if (!await send("/api/dynamic/sections", { body: { view: which, reset: true } })) return;
  toast(`${NAMES[which]} view started over`, { action: "Undo", run: undoTo(which, before, apps) });
}

async function addTypes() {
  await flush();
  const before = structuredClone(sections);
  if (!await send("/api/dynamic/sections", { body: { view, add: "types" } })) return;
  const added = sections.length - before.length;
  toast(added ? `Added ${plural(added, "section")}` : "Their types were added to sections of the same name", { action: "Undo", run: undoTo(view, before) });
}

function add() {
  const id = randomHex(4);
  openCard(id);
  sections.push({ id, name: "New section", takes: [] });
  draw();
  keep();
  const name = $(".setup-section-top .input", allCards().at(-1));
  name.scrollIntoView({ block: "nearest" });
  name.select();
}

// Kept in the order the cards are now in, once one has been dropped.
sortable($("#sort-sections"), {
  draggable: ".setup-section", handle: ".setup-section-top", filter: "input, button", preventOnFilter: false,
  fallbackOnBody: false, ghostClass: "is-drop-here", animation: 200, easing: "cubic-bezier(.2, .8, .3, 1)",
  onEnd: () => change(() => { sections = allCards().map((el) => find(el.dataset.id)).filter(Boolean); }),
});
dropsOn($("#bin-apps"), on);
dropsOn($("#bin-hidden"), on);
$$('input[name="sort-view"]').forEach((radio) => radio.addEventListener("change", () => showView(radio.value)));
$("#bin-find").addEventListener("input", drawBin);
$("#bin-types").addEventListener("click", addTypes);
$("#sort-add").addEventListener("click", add);
$("#sort-reset").addEventListener("click", startOver);
$("#sort-homepage").addEventListener("change", async (e) => {
  await flush();
  if (!await send("/api/dynamic/homepage", { body: { sorted: e.target.checked } })) drawSwitch();
});

/* The setup's sections, in two kinds, each a step of its own. Smart ones take
 * apps by their rules; manual ones hold what was put in them, which leaves the
 * smart ones. Each is a card, dragged to its place among its own kind; manual
 * ones come first, and Unassigned, which can't be moved, last. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { sortable } from "./drag.js";
import { drawCount, drawHolds, RULES } from "./setup-holds.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

const OTHER = "other";
const WAYS = { purpose: "by type", machine: "by machine" };
// In the order they are kept: manual ones first.
const lists = { manual: $("#setup-manual"), auto: $("#setup-auto") };
const rows = new Map();     // section id -> element
const opened = new Set();   // those showing what they hold
let sections = [];          // as they are being changed
let timer = null;

const find = (id) => sections.find((each) => each.id === id);
const kindOf = (section) => (section.manual ? "manual" : "auto");
const blank = () => ({ categories: [], machines: [], stacks: [], words: [] });

// Typing is kept a moment after the last letter, or when the window closes; the
// rest at once.
function keep(soon = false) {
  clearTimeout(timer);
  const run = () => { timer = null; return send("/api/dynamic/sections", { body: { sections } }); };
  if (soon) timer = setTimeout(run, 400); else run();
}
$("#dynamic-setup").addEventListener("close", () => { if (timer) keep(); });

function change(fn, soon = false) {
  fn();
  draw();
  keep(soon);
}

// Kept in the order the cards are now in, once one has been dropped.
function reorder() {
  const ids = Object.values(lists).flatMap((list) => $$(".setup-section", list).map((row) => row.dataset.id));
  change(() => { sections = [...ids.map(find).filter(Boolean), ...sections.filter((each) => !ids.includes(each.id))]; });
}

function setRule(id, rule, value, on) {
  const held = find(id).match[rule];
  change(() => { find(id).match[rule] = on ? [...held, value] : held.filter((each) => each !== value); });
}

function summary(section) {
  if (section.manual) return "";
  if (section.id === OTHER) return "";
  const held = RULES.map(([rule, label, choices]) => {
    const known = new Map(choices(section));
    return [label, section.match[rule].map((each) => known.get(each) || each)];
  });
  const said = [...held, ["Words", section.match.words]].filter(([, found]) => found.length).map(([label, found]) => `${label}: ${found.join(", ")}`);
  return said.length ? said.join(". ") : "Adds nothing automatically yet";
}

// What each part of the panel does, for one section. Unticked, an app goes back
// to the automatic sections.
const handlers = (id) => ({
  app: (key, ticked) => send("/api/dynamic/apps", { body: { key, section: ticked ? id : "" } }),
  rule: (rule, value, ticked) => setRule(id, rule, value, ticked),
  words: (words) => change(() => { find(id).match.words = words; }, true),
});

function toggle(id) {
  if (!opened.delete(id)) opened.add(id);
  draw();
}

// A card: its header is what it is dragged by, and its chevron opens what it holds.
// Unassigned is always open, and stays where it is.
function makeRow(id) {
  const fixed = id === OTHER;
  const remove = () => change(() => sections.splice(sections.indexOf(find(id)), 1));
  const row = h("div", { class: "setup-section", dataset: { id } },
    h("div", { class: "setup-section-top", title: fixed ? "" : "Drag to move" },
      h("span", { class: "setup-grip", "aria-hidden": "true" }, !fixed && svg("grip")),
      h("button", { type: "button", class: "iconbtn iconbtn--small setup-chevron", hidden: fixed, onclick: () => toggle(id) }, svg("chevron")),
      h("input", { class: "input", "aria-label": "Section name", maxlength: 80, oninput: (e) => change(() => { find(id).name = e.target.value; }, true) }),
      h("span", { class: "note setup-count" }),
      h("button", { type: "button", class: "iconbtn iconbtn--small iconbtn--danger", hidden: fixed, "aria-label": "Remove this section", title: "Remove this section", onclick: remove }, svg("delete"))),
    h("p", { class: "note setup-summary" }),
    h("div", { class: "setup-fold" }, h("div", { class: "setup-rules" }, h("div", { class: "setup-rules-in" }))));
  rows.set(id, row);
  return row;
}

function drawRow(section) {
  const row = rows.get(section.id) || makeRow(section.id);
  const name = $(".setup-section-top .input", row);
  if (document.activeElement !== name) name.value = section.name;
  name.readOnly = !!section.type || section.id === OTHER;
  name.title = section.type ? "Named for the type of app it is made for" : "";
  const open = opened.has(section.id) || section.id === OTHER;
  const chevron = $(".setup-chevron", row);
  chevron.setAttribute("aria-expanded", String(open));
  chevron.setAttribute("aria-label", open ? "Hide what it holds" : "Show what it holds");
  drawCount($(".setup-count", row), section.id);
  const said = summary(section);
  setText($(".setup-summary", row), said);
  $(".setup-summary", row).hidden = !said;
  if (open) drawHolds($(".setup-rules-in", row), section, handlers(section.id));
  // What it holds stays drawn while it folds away, but can't be reached.
  row.classList.toggle("is-open", open);
  $(".setup-fold", row).inert = !open;
  return row;
}

function draw() {
  Object.entries(lists).forEach(([kind, list]) => {
    const same = sections.filter((each) => kindOf(each) === kind && each.id !== OTHER);
    setChildren(list, same.map(drawRow));
  });
  setChildren($("#setup-unassigned"), sections.filter((each) => each.id === OTHER).map(drawRow));
  $("#setup-manual-none").hidden = sections.some((each) => each.manual);
  for (const id of rows.keys()) if (!find(id)) rows.delete(id);
}

// ————— Starting points —————

const undoTo = (before, apps = []) => () => send("/api/dynamic/sections", { body: { sections: before } })
  .then((done) => done && apps.length && send("/api/dynamic/apps", { body: { apps } }));

async function layOut(way) {
  const before = structuredClone(sections);
  if (!await send("/api/dynamic/sections", { body: { preset: way } })) return;
  opened.clear();
  toast(`Smart sections laid out ${WAYS[way]}`, { action: "Undo", run: undoTo(before) });
}

async function importHomepage() {
  const found = await send("/api/dynamic/import", { body: {} });
  if (!found) return;
  const { moved, sections: before, apps } = found.undo;
  toast(moved ? `Moved ${plural(moved, "entry", "entries")} from Homepage into manual sections` : "Nothing in Homepage's files to import",
    moved ? { action: "Undo", run: undoTo(before, apps) } : {});
}

// What is in Other that a section by its type would take: the reason to offer one.
const typedInOther = () => data.apps.filter((found) => found.section === OTHER && !found.hidden && !found.held && found.category);
const kinds = (list) => Object.fromEntries(list.map((each) => [each.id, each.match.categories.length]));

async function addTypes() {
  const before = structuredClone(sections);
  if (!await send("/api/dynamic/sections", { body: { add: "types" } })) return;
  const was = kinds(before);
  const added = sections.filter((each) => !(each.id in was)).length;
  const widened = sections.filter((each) => each.id in was && kinds([each])[each.id] > was[each.id]).length;
  const said = [added && plural(added, "section by type", "sections by type"), widened && `${plural(widened, "section")} now also adding apps by type`];
  toast(`Added ${said.filter(Boolean).join(", and ")}`, { action: "Undo", run: undoTo(before) });
}

function drawTypes() {
  const waiting = typedInOther();
  $("#setup-add-types").hidden = !waiting.length;
  const hint = $("#setup-types-hint");
  hint.hidden = !waiting.length;
  setText(hint, `${plural(waiting.length, "app")} in Unassigned ${waiting.length === 1 ? "has" : "have"} a type. Add smart sections puts each type in a section of its own, or adds it to the smart section of the same name.`);
}

function add(manual) {
  const id = randomHex(4);
  const at = manual ? sections.findIndex((each) => !each.manual) : sections.findIndex((each) => each.id === OTHER);
  opened.add(id);
  sections.splice(at < 0 ? sections.length : at, 0, { id, name: manual ? "My section" : "New section", manual, match: blank() });
  draw();
  keep();
  $(".setup-section-top .input", rows.get(id)).select();
}

// What the server has is what is shown, unless something typed is still on its way.
onData(() => {
  if (!timer) sections = structuredClone(data.kept);
  draw();
  drawTypes();
});
// Each kind is dragged among its own. A name that can be typed in is not a handle.
Object.values(lists).forEach((list) => sortable(list, {
  draggable: ".setup-section", handle: ".setup-section-top", filter: "input:not([readonly]), button", preventOnFilter: false,
  fallbackOnBody: false, ghostClass: "is-drop-here", animation: 200, easing: "cubic-bezier(.2, .8, .3, 1)",
  onEnd: reorder,
}));

$$("#setup-ways [data-preset]").forEach((button) => button.addEventListener("click", () => layOut(button.dataset.preset)));
$("#setup-add-section").addEventListener("click", () => add(false));
$("#setup-add-manual").addEventListener("click", () => add(true));
$("#setup-add-types").addEventListener("click", addTypes);
$("#setup-import").addEventListener("click", importHomepage);

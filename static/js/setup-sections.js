/* The setup's second step: the sections, in two kinds. Automatic ones take apps by
 * their rules; manual ones hold what was put in them, which leaves the automatic
 * ones. Each kind keeps its own order, and manual ones come first. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { drawCount, drawHolds, RULES } from "./setup-holds.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

const OTHER = "other";
const WAYS = { purpose: "by type", machine: "by machine" };
const lists = { auto: $("#setup-auto"), manual: $("#setup-manual") };
const rows = new Map();     // section id -> element
const opened = new Set();   // those showing what they hold
let sections = [];          // as they are being changed
let timer = null;

const find = (id) => sections.find((each) => each.id === id);
const kindOf = (section) => (section.manual ? "manual" : "auto");
const blank = () => ({ categories: [], machines: [], groups: [], stacks: [], words: [] });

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

// Past the next of its own kind.
function move(id, by) {
  const section = find(id);
  const same = sections.filter((each) => kindOf(each) === kindOf(section));
  const other = same[same.indexOf(section) + by];
  if (!other) return;
  change(() => {
    const [a, b] = [sections.indexOf(section), sections.indexOf(other)];
    [sections[a], sections[b]] = [sections[b], sections[a]];
  });
}

function setRule(id, rule, value, on) {
  const held = find(id).match[rule];
  change(() => { find(id).match[rule] = on ? [...held, value] : held.filter((each) => each !== value); });
}

function summary(section) {
  if (section.manual) return "Holds what you put in it";
  if (section.id === OTHER) return "Whatever fits nowhere else";
  const held = RULES.map(([rule, label, choices]) => {
    const known = new Map(choices());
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

function makeRow(id) {
  const button = (label, icon, run, look = "") => h("button", { type: "button", class: `iconbtn iconbtn--small ${look}`, "aria-label": label, title: label, onclick: run }, svg(icon));
  const row = h("div", { class: "setup-section", dataset: { id } },
    h("div", { class: "setup-section-top" },
      button("Move up", "up", () => move(id, -1)), button("Move down", "down", () => move(id, 1)),
      h("input", { class: "input", "aria-label": "Section name", maxlength: 80, oninput: (e) => change(() => { find(id).name = e.target.value; }, true) }),
      h("span", { class: "note setup-count" }),
      h("button", { type: "button", class: "btn btn--small setup-holds", onclick: () => toggle(id) }, "What it holds"),
      // Other can't be removed; its place is kept, so the rows stay in line.
      id !== OTHER ? button("Remove this section", "delete", () => change(() => sections.splice(sections.indexOf(find(id)), 1)), "iconbtn--danger")
        : h("span", { class: "iconbtn iconbtn--small", "aria-hidden": "true" })),
    h("p", { class: "note setup-summary" }),
    h("div", { class: "setup-rules", hidden: true }));
  rows.set(id, row);
  return row;
}

function drawRow(section, i, same) {
  const row = rows.get(section.id) || makeRow(section.id);
  const [up, down, name] = $(".setup-section-top", row).children;
  const panel = $(".setup-rules", row);
  up.disabled = i === 0;
  down.disabled = i === same.length - 1;
  if (document.activeElement !== name) name.value = section.name;
  name.readOnly = !!section.type;
  name.title = section.type ? "Named for the type of app it is made for" : "";
  drawCount($(".setup-count", row), section.id);
  setText($(".setup-summary", row), summary(section));
  $(".setup-holds", row).setAttribute("aria-expanded", String(opened.has(section.id)));
  if (opened.has(section.id)) drawHolds(panel, section, handlers(section.id));
  panel.hidden = !opened.has(section.id);
  return row;
}

function draw() {
  Object.entries(lists).forEach(([kind, list]) => {
    const same = sections.filter((each) => kindOf(each) === kind);
    setChildren(list, same.map((section, i) => drawRow(section, i, same)));
  });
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
  toast(`Automatic sections laid out ${WAYS[way]}`, { action: "Undo", run: undoTo(before) });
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
  setText(hint, `${plural(waiting.length, "app")} in Other ${waiting.length === 1 ? "has" : "have"} a type. Add automatic sections puts each type in a section of its own, or adds it to the automatic section of the same name.`);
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

// ————— The two kinds —————

function showTab(tab) {
  $$(".setup-tabs [data-tab]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.tab === tab));
    button.setAttribute("aria-selected", String(button.dataset.tab === tab));
  });
  $$(".setup-tab").forEach((panel) => { panel.hidden = panel.dataset.tab !== tab; });
}

// What the server has is what is shown, unless something typed is still on its way.
onData(() => {
  if (!timer) sections = structuredClone(data.kept);
  draw();
  drawTypes();
});
$$(".setup-tabs [data-tab]").forEach((button) => button.addEventListener("click", () => showTab(button.dataset.tab)));
$$("#setup-ways [data-preset]").forEach((button) => button.addEventListener("click", () => layOut(button.dataset.preset)));
$("#setup-add-section").addEventListener("click", () => add(false));
$("#setup-add-manual").addEventListener("click", () => add(true));
$("#setup-add-types").addEventListener("click", addTypes);
$("#setup-import").addEventListener("click", importHomepage);
showTab("auto");

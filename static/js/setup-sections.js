/* The setup's second step: the sections, in their order, and what each holds. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { drawCount, drawHolds, RULES } from "./setup-holds.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

const OTHER = "other";
const WAYS = { purpose: "by type", machine: "by machine", homepage: "as in Homepage" };
const list = $("#setup-sections");
const rows = new Map();     // section id -> element
const opened = new Set();   // those showing what they hold
let sections = [];          // as they are being changed
let timer = null;

const find = (id) => sections.find((each) => each.id === id);
const blank = () => ({ categories: [], machines: [], groups: [], stacks: [], words: [] });

// Typing is kept a moment after the last letter; the rest at once.
function keep(soon = false) {
  clearTimeout(timer);
  const run = () => { timer = null; return send("/api/dynamic/sections", { body: { sections } }); };
  if (soon) timer = setTimeout(run, 400); else run();
}

function change(fn, soon = false) {
  fn();
  draw();
  keep(soon);
}

function move(id, by) {
  const at = sections.indexOf(find(id));
  change(() => sections.splice(at + by, 0, ...sections.splice(at, 1)));
}

function setRule(id, rule, value, on) {
  const held = find(id).match[rule];
  change(() => { find(id).match[rule] = on ? [...held, value] : held.filter((each) => each !== value); });
}

function summary(section) {
  if (section.id === OTHER) return "Whatever fits nowhere else";
  const held = RULES.map(([rule, label, choices]) => {
    const known = new Map(choices());
    return [label, section.match[rule].map((each) => known.get(each) || each)];
  });
  const said = [...held, ["Words", section.match.words]].filter(([, found]) => found.length).map(([label, found]) => `${label}: ${found.join(", ")}`);
  return said.length ? said.join(". ") : "Only what you move here yourself";
}

// What each part of the panel does, for one section.
const handlers = (id) => ({
  app: (key, ticked) => send("/api/dynamic/apps", { body: ticked ? { key, section: id } : { key, leave: id } }),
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

function drawRow(section, i) {
  const row = rows.get(section.id) || makeRow(section.id);
  const [up, down, name] = $(".setup-section-top", row).children;
  const panel = $(".setup-rules", row);
  up.disabled = i === 0;
  down.disabled = i === sections.length - 1;
  if (document.activeElement !== name) name.value = section.name;
  drawCount($(".setup-count", row), section.id);
  setText($(".setup-summary", row), summary(section));
  const holds = $(".setup-holds", row);
  if (holds) holds.setAttribute("aria-expanded", String(opened.has(section.id)));
  if (opened.has(section.id)) drawHolds(panel, section, handlers(section.id));
  panel.hidden = !opened.has(section.id);
  return row;
}

function draw() {
  setChildren(list, sections.map(drawRow));
  for (const id of rows.keys()) if (!find(id)) rows.delete(id);
}

async function layOut(way) {
  const before = structuredClone(sections);
  if (!await send("/api/dynamic/sections", { body: { preset: way } })) return;
  opened.clear();
  toast(`Laid out ${WAYS[way]}`, { action: "Undo", run: () => send("/api/dynamic/sections", { body: { sections: before } }) });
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
  toast(`Added ${said.filter(Boolean).join(", and ")}`, { action: "Undo", run: () => send("/api/dynamic/sections", { body: { sections: before } }) });
}

function drawTypes() {
  const waiting = typedInOther();
  $("#setup-add-types").hidden = !waiting.length;
  const hint = $("#setup-types-hint");
  hint.hidden = !waiting.length;
  setText(hint, `${plural(waiting.length, "app")} in Other ${waiting.length === 1 ? "has" : "have"} a type. Add automatic sections puts each type in a section of its own, or adds it to a section of the same name, which then holds both what you put there and what comes by itself.`);
}

function add() {
  const id = randomHex(4);
  const at = sections.findIndex((each) => each.id === OTHER);
  opened.add(id);
  sections.splice(at < 0 ? sections.length : at, 0, { id, name: "New section", match: blank() });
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
$$("#setup-ways [data-preset]").forEach((button) => button.addEventListener("click", () => layOut(button.dataset.preset)));
$("#setup-add-section").addEventListener("click", add);
$("#setup-add-types").addEventListener("click", addTypes);

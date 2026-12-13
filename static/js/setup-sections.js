/* The setup's second step: the sections, in their order, and what each holds. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { data, onData, send, valuesOf } from "./setup-data.js";
import { toast } from "./toast.js";

const OTHER = "other";
const WAYS = { purpose: "by what they do", machine: "by machine", homepage: "as in Homepage" };
const list = $("#setup-sections");
const rows = new Map();     // section id -> element
const opened = new Set();   // those showing what they hold
let sections = [];          // as they are being changed
let timer = null;

// What a section can hold: [what the server calls it, what it is called here, the choices].
const RULES = [
  ["categories", "Kinds of app", () => data.categories.map((each) => [each.id, each.name])],
  ["machines", "Machines", () => data.machines.map((each) => [each.id, each.name])],
  ["groups", "Groups in your files", () => valuesOf((found) => found.static && found.static.group).map((each) => [each, each])],
  ["stacks", "Compose stacks", () => valuesOf((found) => found.stack).map((each) => [each, each])],
];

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

const appsIn = (id) => data.apps.filter((found) => !found.hidden && !found.held && found.section === id);

// What it holds now, by name, so the count beside it is never a mystery.
function drawHeld(id, panel) {
  const names = appsIn(id).map((found) => found.name);
  setText($(".setup-held", panel), names.length ? `In it now: ${names.join(", ")}` : "Nothing is in it now.");
}

// The boxes are drawn again whenever what they say would differ, but not under
// someone typing words in the field below them.
function drawRules(id, panel) {
  const section = find(id);
  const choices = RULES.map(([rule, label, choose]) => [rule, label, choose()]);
  const drawn = JSON.stringify([section.match, choices]);
  const typing = panel.contains(document.activeElement) && document.activeElement.type === "text";
  if (panel.dataset.drawn !== drawn && !typing) drawBoxes(id, panel, section, choices, drawn);
  drawHeld(id, panel);
}

function drawBoxes(id, panel, section, choices, drawn) {
  panel.dataset.drawn = drawn;
  const boxes = choices.filter(([, , found]) => found.length)
    .map(([rule, label, found]) => h("fieldset", { class: "setup-rule" }, h("legend", {}, label),
      found.map(([value, text]) => h("label", { class: "check" },
        h("input", { type: "checkbox", checked: section.match[rule].includes(value), onchange: (e) => setRule(id, rule, value, e.target.checked) }), text))));
  const words = h("input", {
    class: "input", value: section.match.words.join(", "), placeholder: "tube, camera",
    oninput: (e) => change(() => { find(id).match.words = e.target.value.split(",").map((word) => word.trim()).filter(Boolean); }, true),
  });
  panel.replaceChildren(h("p", { class: "note setup-held" }), ...boxes, h("label", { class: "field" }, h("span", { class: "label" }, "Words in a name", h("span", { class: "note" }, "with commas between")), words));
}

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
      id !== OTHER && h("button", { type: "button", class: "btn btn--small setup-holds", onclick: () => toggle(id) }, "What it holds"),
      id !== OTHER && button("Remove this section", "delete", () => change(() => sections.splice(sections.indexOf(find(id)), 1)), "iconbtn--danger")),
    h("p", { class: "note setup-summary" }),
    h("div", { class: "setup-rules", hidden: true }));
  rows.set(id, row);
  return row;
}

function drawRow(section, i) {
  const row = rows.get(section.id) || makeRow(section.id);
  const [up, down, name] = $(".setup-section-top", row).children;
  const panel = $(".setup-rules", row);
  const here = appsIn(section.id);
  up.disabled = i === 0;
  down.disabled = i === sections.length - 1;
  if (document.activeElement !== name) name.value = section.name;
  setText($(".setup-count", row), plural(here.length, "app"));
  $(".setup-count", row).title = here.map((found) => found.name).join(", ");
  setText($(".setup-summary", row), summary(section));
  const holds = $(".setup-holds", row);
  if (holds) holds.setAttribute("aria-expanded", String(opened.has(section.id)));
  if (opened.has(section.id)) drawRules(section.id, panel);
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
});
$$("#setup-ways [data-preset]").forEach((button) => button.addEventListener("click", () => layOut(button.dataset.preset)));
$("#setup-add-section").addEventListener("click", add);

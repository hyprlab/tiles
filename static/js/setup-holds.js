/* What a section holds, in the setup. A manual section's apps are ticked: untick
 * one to send it back to the automatic sections, or tick another to move it in.
 * An automatic section lists what its rules bring in, and the rules under it. */
import { h, setText } from "./dom.js";
import { data, fileChip, sharedStacks } from "./setup-data.js";

// What brings apps in: [what the server calls it, what it is called here, the
// choices for this section].
export const RULES = [
  ["categories", "Kinds of app", () => data.categories.map((each) => [each.id, each.name])],
  ["machines", "Machines", () => data.machines.map((each) => [each.id, each.name])],
  ["stacks", "Docker Compose stacks", (section) => sharedStacks(section.match.stacks).map((each) => [each, each])],
];

const OTHER = "other";
const shown = () => data.apps.filter((found) => !found.hidden && !found.held);
export const appsIn = (id) => shown().filter((found) => found.section === id);
const sectionName = (id) => (data.kept.find((each) => each.id === id) || {}).name || "Unassigned";

const box = (checked, onchange, ...words) => h("label", { class: "check" }, h("input", { type: "checkbox", checked, onchange }), h("span", {}, ...words));
const part = (title, hint, ...children) => h("fieldset", { class: "setup-rule" }, h("legend", {}, title, hint && h("span", { class: "note" }, hint)), ...children);
// Under an app's name: the file it came from, and a word on where it is.
const under = (found, words) => {
  const said = [fileChip(found), words].filter(Boolean);
  return said.length > 0 && h("span", { class: "note setup-from" }, ...said);
};

// ————— A manual section —————

const finding = new Map();   // section id -> what was typed to find another app

// Show only the other apps whose name or section has every word typed.
function narrow(list, text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  [...list.children].forEach((each) => { each.hidden = !words.every((word) => each.textContent.toLowerCase().includes(word)); });
}

function drawToAdd(section, rest, app) {
  const list = h("div", { class: "setup-others" }, rest.map((found) => app(found, false)));
  const find = h("input", {
    class: "input", type: "search", value: finding.get(section.id) || "", placeholder: "Find an app to put here",
    "aria-label": "Find an app to put here",
    oninput: (e) => { finding.set(section.id, e.target.value); narrow(list, e.target.value); },
  });
  narrow(list, find.value);
  return part("Add apps", "", find, list);
}

function drawManual(section, on) {
  const here = appsIn(section.id);
  const rest = shown().filter((found) => found.section !== section.id);
  // Ticked, where it would go without this; not, where it is now.
  const app = (found, inIt) => box(inIt, (e) => on.app(found.key, e.target.checked), h("span", {}, found.name),
    under(found, inIt ? `otherwise in ${sectionName(found.auto.section)}` : sectionName(found.section)));
  return [
    part("In this section", here.length ? "Untick one to send it back to the automatic sections" : "Nothing yet", ...here.map((found) => app(found, true))),
    rest.length > 0 && drawToAdd(section, rest, app),
  ];
}

// ————— An automatic section —————

// Unassigned says what still needs a section; the others, what they hold.
function drawMembers(section) {
  const here = appsIn(section.id);
  const [title, hint, none] = section.id === OTHER
    ? ["Needs a section", "Tick something above that takes it, or put it in a manual section on the next step", "Nothing: every app has a section"]
    : ["In this section now", "To take one out, put it in a manual section", "Nothing yet"];
  return [part(title, here.length ? hint : none, ...here.map((found) => h("div", { class: "setup-member" }, h("span", {}, found.name), under(found))))];
}

function drawRules(section, on) {
  if (section.id === OTHER) return [];
  const rules = RULES.map(([rule, label, choose]) => [rule, label, choose(section)]).filter(([, , found]) => found.length)
    .map(([rule, label, found]) => part(label, "",
      ...found.map(([value, text]) => box(section.match[rule].includes(value), (e) => on.rule(rule, value, e.target.checked), text))));
  const words = h("input", {
    class: "input", value: section.match.words.join(", "), placeholder: "tube, camera",
    oninput: (e) => on.words(e.target.value.split(",").map((word) => word.trim()).filter(Boolean)),
  });
  return [
    h("h5", { class: "setup-also" }, "Add automatically",
      h("span", { class: "note" }, "Any app that matches something ticked here goes in this section, including new apps found later.")),
    ...rules,
    h("label", { class: "field" }, h("span", { class: "label" }, "Words in a name", h("span", { class: "note" }, "with commas between")), words),
  ];
}

// Each part is drawn again whenever what it shows would differ; the rules, not
// while someone types words in them, though the apps above follow the words.
function redraw(el, drawn, make) {
  if (el.dataset.drawn === drawn) return;
  el.dataset.drawn = drawn;
  el.replaceChildren(...make());
}

// on: { app(key, ticked), rule(rule, value, ticked), words(list) }.
export function drawHolds(panel, section, on) {
  if (!panel.childElementCount) panel.append(h("div", { class: "setup-holds-apps" }), h("div", { class: "setup-holds-rules" }));
  const [apps, rules] = panel.children;
  const where = JSON.stringify([data.kept.map((each) => [each.id, each.name]), shown().map((found) => [found.key, found.name, found.section, found.auto.section])]);
  redraw(apps, where, () => (section.manual ? drawManual(section, on) : drawMembers(section)));
  const typing = rules.contains(document.activeElement) && document.activeElement.type === "text";
  if (!typing) redraw(rules, JSON.stringify([section.manual, section.match, RULES.map(([, , choose]) => choose(section))]), () => (section.manual ? [] : drawRules(section, on)));
}

// The count beside the name, with the names it is made of when pointed at.
export function drawCount(el, id) {
  const here = appsIn(id);
  setText(el, `${here.length} ${here.length === 1 ? "app" : "apps"}`);
  el.title = here.map((found) => found.name).join(", ");
}

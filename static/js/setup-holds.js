/* What a section holds, in the setup: the apps in it, ticked, and what brings
 * apps in by itself. Ticking an app puts it there and unticking takes it out, so
 * what is ticked is always what is in it; ticking a kind of app, a machine, a
 * group or a stack brings in every app that is one, now and later. */
import { $, h, setText } from "./dom.js";
import { data, fileChip, valuesOf } from "./setup-data.js";

// What brings apps in: [what the server calls it, what it is called here, the choices].
export const RULES = [
  ["categories", "Kinds of app", () => data.categories.map((each) => [each.id, each.name])],
  ["machines", "Machines", () => data.machines.map((each) => [each.id, each.name])],
  ["groups", "Groups in your files", () => valuesOf((found) => found.static && found.static.group).map((each) => [each, each])],
  ["stacks", "Compose stacks", () => valuesOf((found) => found.stack).map((each) => [each, each])],
];

const shown = () => data.apps.filter((found) => !found.hidden && !found.held);
export const appsIn = (id) => shown().filter((found) => found.section === id);
const sectionName = (id) => (data.kept.find((each) => each.id === id) || {}).name || "Other";

const OTHER = "other";
const box = (checked, onchange, ...words) => h("label", { class: "check" }, h("input", { type: "checkbox", checked, onchange }), h("span", {}, ...words));
const part = (title, hint, ...children) => h("fieldset", { class: "setup-rule" }, h("legend", {}, title, hint && h("span", { class: "note" }, hint)), ...children);

const finding = new Map();   // section id -> what was typed to find another app

// Show only the other apps whose name or section has every word typed.
function narrow(list, text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  [...list.children].forEach((each) => { each.hidden = !words.every((word) => each.textContent.toLowerCase().includes(word)); });
}

function drawOthers(section, rest, app) {
  const list = h("div", { class: "setup-others" }, rest.map((found) => app(found, false)));
  const find = h("input", {
    class: "input", type: "search", value: finding.get(section.id) || "", placeholder: "Find an app to move here",
    "aria-label": "Find an app to move here",
    oninput: (e) => { finding.set(section.id, e.target.value); narrow(list, e.target.value); },
  });
  narrow(list, find.value);
  return part("Other apps", "", find, list);
}

// In Other, what fits no other section can't be taken out of it: there is
// nowhere else for it to go. Ticking it in another section moves it there.
function stuck(section, found) {
  return section.id === OTHER && found.auto.section === OTHER;
}

function drawApps(section, on) {
  const here = appsIn(section.id);
  const rest = shown().filter((found) => found.section !== section.id);
  const app = (found, inIt) => {
    // Under its name, the file it came from and the section it is in now.
    const under = [fileChip(found), !inIt && sectionName(found.section)].filter(Boolean);
    const el = box(inIt, (e) => on.app(found.key, e.target.checked), h("span", {}, found.name), under.length > 0 && h("span", { class: "note setup-from" }, ...under));
    if (inIt && stuck(section, found)) {
      $("input", el).disabled = true;
      el.title = "It fits no other section. Tick it in another one to move it there.";
    }
    return el;
  };
  return [
    part("In this section", here.length ? "" : "Nothing yet", ...here.map((found) => app(found, true))),
    rest.length > 0 && drawOthers(section, rest, app),
  ];
}

function drawRules(section, on) {
  if (section.id === OTHER) {
    return [h("p", { class: "note setup-also-other" }, "And by itself, every app that fits no other section.")];
  }
  const rules = RULES.map(([rule, label, choose]) => [rule, label, choose()]).filter(([, , found]) => found.length)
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

// Each part is drawn again whenever what it shows would differ; what brings apps
// in, not while someone types words in it, though the apps above follow the words.
function redraw(el, drawn, make) {
  if (el.dataset.drawn === drawn) return;
  el.dataset.drawn = drawn;
  el.replaceChildren(...make());
}

// on: { app(key, ticked), rule(rule, value, ticked), words(list) }.
export function drawHolds(panel, section, on) {
  if (!panel.childElementCount) panel.append(h("div", { class: "setup-holds-apps" }), h("div", { class: "setup-holds-rules" }));
  const [apps, rules] = panel.children;
  redraw(apps, JSON.stringify(shown().map((found) => [found.key, found.name, found.section])), () => drawApps(section, on));
  const typing = rules.contains(document.activeElement) && document.activeElement.type === "text";
  if (!typing) redraw(rules, JSON.stringify([section.match, RULES.map(([, , choose]) => choose())]), () => drawRules(section, on));
}

// The count beside the name, with the names it is made of when pointed at.
export function drawCount(el, id) {
  const here = appsIn(id);
  setText(el, `${here.length} ${here.length === 1 ? "app" : "apps"}`);
  el.title = here.map((found) => found.name).join(", ");
}

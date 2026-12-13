/* The setup's last step: every app that was found, and where it is shown. */
import { $, h, setChildren, setText, svg } from "./dom.js";
import { open } from "./dynamic.js";
import { paint } from "./icon-render.js";
import { data, fileChip, onData, send } from "./setup-data.js";

const list = $("#setup-apps");
const search = $("#setup-find");
const rows = new Map();   // app key -> element

const say = (key, what) => send("/api/dynamic/apps", { body: { key, ...what } });
const nameOf = (id) => (data.kept.find((each) => each.id === id) || {}).name || "Other";

// Where it was found; the file it is in has a chip of its own beside its name.
function fromWhere(found) {
  const group = found.static && `under ${found.static.group}`;
  return found.container ? [`${found.where}, ${found.container}`, group].filter(Boolean).join(", ") : group;
}

function makeRow(key) {
  const row = h("div", { class: "setup-app", dataset: { key } },
    h("span", { class: "plate" }),
    h("div", { class: "setup-app-words" }, h("span", {}, h("strong", {}), h("span", {})), h("span", { class: "note" })),
    h("select", { class: "input", "aria-label": "Section", onchange: (e) => say(key, { section: e.target.value }) }),
    h("label", { class: "check" }, h("input", { type: "checkbox", onchange: (e) => say(key, { hidden: !e.target.checked }) }), "Show"),
    h("button", { type: "button", class: "iconbtn iconbtn--small", onclick: () => open.app(key, data.apps) }, svg("edit")));
  rows.set(key, row);
  return row;
}

// Only when they change: a list open under the pointer must not be made again.
function drawChoices(select, found) {
  const choices = [["", `By itself: ${nameOf(found.auto.section)}`], ...data.kept.map((each) => [each.id, each.name])];
  const drawn = JSON.stringify(choices);
  if (select.dataset.drawn !== drawn) {
    select.dataset.drawn = drawn;
    select.replaceChildren(...choices.map(([value, label]) => h("option", { value }, label)));
  }
  select.value = found.pinned.section || "";
}

function drawRow(found) {
  const row = rows.get(found.key) || makeRow(found.key);
  const [plate, words, select, shown, pencil] = row.children;
  const art = `${found.icon}|${found.name}`;
  if (plate.dataset.drawn !== art) {
    plate.dataset.drawn = art;
    paint(plate, found.icon, found.abbr || found.name.slice(0, 1));
  }
  const [name, chip] = words.firstChild.children;
  setText(name, found.name);
  chip.replaceChildren(...[fileChip(found)].filter(Boolean));
  setText(words.lastChild, fromWhere(found));
  drawChoices(select, found);
  $("input", shown).checked = !found.hidden;
  pencil.setAttribute("aria-label", `Edit ${found.name}`);
  return row;
}

function matches(found) {
  const text = [found.name, found.where, found.container, found.image, found.href].join(" ").toLowerCase();
  return search.value.toLowerCase().split(/\s+/).every((word) => text.includes(word));
}

const part = (title, found) => (found.length ? [h("h4", { class: "quiet-title" }, title), ...found.map(drawRow)] : []);

function draw() {
  const found = data.apps.filter(matches);
  const on = found.filter((each) => !each.hidden && !each.held);
  const parts = data.kept.flatMap((section) => part(section.name, on.filter((each) => each.section === section.id)));
  const off = part("Not on the dashboard", found.filter((each) => each.hidden || each.held));
  setChildren(list, [...parts, ...off]);
  if (!found.length) list.replaceChildren(h("p", { class: "note" }, data.apps.length ? "No app matches that." : "No app has been found yet."));
  for (const key of rows.keys()) if (!data.apps.some((each) => each.key === key)) rows.delete(key);
}

onData(draw);
search.addEventListener("input", draw);

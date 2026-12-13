/* One app on the Dynamic Dashboard: what was found about it is filled in, and
 * whatever is changed is kept over it. A field put back to what was found follows
 * the machine again. */
import { openChooser } from "./chooser.js";
import { $, h, setText } from "./dom.js";
import { model, open } from "./dynamic.js";
import { paint } from "./icon-render.js";
import { isPlain } from "./kinds.js";
import { send } from "./setup-data.js";
import { app as page, editItem } from "./store.js";

const dialog = $("#dynamic-app");
const TEXTS = ["name", "href", "icon", "description"];
const field = (name) => $(`#da-${name}`);
let shown = null;   // the app in the window

const everyApp = () => model.sections.flatMap((section) => section.apps);
const sectionName = (id) => (model.sections.find((section) => section.id === id) || {}).name || "Other";

function sourceOf(found) {
  const file = found.static && `${found.static.kind}.yaml, in ${found.static.group}`;
  const machine = found.container && `Found on ${found.where || "a machine"} as ${found.container}${found.image ? ` (${found.image})` : ""}`;
  return [machine, file && (machine ? `also in ${file}` : `From ${file}`)].filter(Boolean).join(", ");
}

const option = (value, label) => h("option", { value }, label);

function drawPlate() {
  paint($("#da-plate"), field("icon").value.trim(), (field("name").value || shown.name).slice(0, 1));
}

function draw(found) {
  shown = found;
  setText($("#dynamic-app-title"), found.name);
  setText($("#da-source"), sourceOf(found));
  TEXTS.forEach((name) => { field(name).value = found[name] || ""; });
  const kind = (model.categories.find((each) => each.id === found.auto.category) || {}).name;
  field("category").replaceChildren(option("", kind ? `As found: ${kind}` : "Not known"), ...model.categories.map((each) => option(each.id, each.name)));
  field("category").value = found.pinned.category || "";
  field("section").replaceChildren(option("", `By itself: ${sectionName(found.auto.section)}`), ...model.sections.map((each) => option(each.id, each.name)));
  field("section").value = found.pinned.section || "";
  field("shown").checked = !found.hidden;
  const file = $("#da-file");
  file.hidden = !found.static;
  if (found.static) setText(file, `Edit in ${found.static.kind}.yaml`);
  drawPlate();
}

// What is said: a text only where it differs from what was found.
function said() {
  const texts = Object.fromEntries(TEXTS.map((name) => {
    const value = field(name).value.trim();
    return [name, value === (shown.auto[name] || "") ? "" : value];
  }));
  const hidden = !field("shown").checked;
  return { key: shown.key, ...texts, category: field("category").value, section: field("section").value, hidden: hidden === shown.auto.hidden ? null : hidden };
}

async function save(e) {
  e.preventDefault();
  if (await send("/api/dynamic/apps", { body: said() })) dialog.close();
}

// The entry itself, in the panel beside the page.
function editInFile() {
  const { kind, group, name } = shown.static;
  const home = page.docs[kind].groups.find((each) => each.name === group && each.items.some((item) => item.name === name && isPlain(item)));
  const item = home && home.items.find((each) => each.name === name);
  document.querySelectorAll("dialog[open]").forEach((each) => each.close());
  if (item) editItem(kind, item.id);
}

// among: the apps to look in, when the caller knows of more than are on the page.
open.app = (key, among = everyApp()) => {
  const found = among.find((each) => each.key === key);
  if (!found) return;
  draw(found);
  dialog.showModal();
  field("name").select();
};

$("#da-form").addEventListener("submit", save);
$("#da-file").addEventListener("click", editInFile);
$("#da-icon-browse").addEventListener("click", () => openChooser(field("icon").value.trim(), (icon) => { field("icon").value = icon; drawPlate(); }));
field("icon").addEventListener("change", drawPlate);

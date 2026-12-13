/* The Dynamic Dashboard: what the server found on the machines, as the sections
 * and links the dashboard draws. It asks again while it is on the screen, and now
 * and then otherwise, so the bar can say when something waits. */
import { api } from "./api.js";
import { $, h, plural, setText } from "./dom.js";
import { hostOf } from "./kinds.js";
import { app, changed, onChange } from "./store.js";
import { toast } from "./toast.js";

const SECOND = 1000;
const ON_IT = 30 * SECOND;
const ELSEWHERE = 120 * SECOND;

// Until the server has answered.
export let model = { ready: false, sections: [], waiting: 0, machines: [], options: {} };
let asked = 0;
let heard = false;

// What other parts do when asked from here: each puts its own in.
export const open = { setup: () => {}, app: () => {}, tank: () => {} };

// Where it is, when there is nothing better to say about it.
function where(href) {
  try { return new URL(href).host; } catch { return hostOf(href); }
}

const toItem = (found) => ({
  id: `dynamic:${found.key}`,
  name: found.name,
  config: { href: found.href, icon: found.icon, description: found.description || where(found.href), abbr: found.abbr },
  state: found.state,
  edit: () => open.app(found.key),
});

// The sections with something in them, as the dashboard draws groups.
export function dynamicGroups() {
  if (!model.ready) return [];
  return model.sections.filter((section) => section.apps.length)
    .map((section) => ({ id: `dynamic:${section.id}`, name: section.name, items: section.apps.map(toItem) }));
}

export function dynamicBlank() {
  const button = (label) => h("button", { class: "btn btn--main", onclick: () => open.setup() }, label);
  if (model.ready) {
    return h("div", { class: "blank" }, h("h2", {}, "Nothing to show yet"),
      h("p", {}, "No app was found on your machines, and services.yaml and bookmarks.yaml are empty."), button("Open the setup"));
  }
  return h("div", { class: "blank" }, h("h2", {}, "Dynamic Dashboard"),
    h("p", {}, "Tiles can automatically scan your machines for Docker containers and add them here. It can also keep track of changes so everything stays up to date. This is non-destructive and always asks you before removing anything."),
    button("Set it up"));
}

function drawBar() {
  const count = $("#tank-count");
  $("#tank-open").hidden = !model.ready;
  count.hidden = !model.waiting;
  setText(count, String(model.waiting));
  $("#tank-open").title = model.waiting ? `${plural(model.waiting, "change")} on your machines waiting for you` : "Changes on your machines";
}

// The newest answer wins. told: something began to wait since the last one.
export function setModel(found) {
  const more = heard && found.waiting > model.waiting;
  model = found;
  heard = true;
  drawBar();
  changed("dynamic");
  if (more && !$("#tank[open]")) toast(`${plural(found.waiting, "change")} on your machines waiting for you`, { action: "See", run: () => open.tank() });
}

export async function loadDynamic() {
  const mine = ++asked;
  const found = await api("/api/dynamic");
  if (mine === asked) setModel(found);
}

let last = 0;
function tick() {
  const every = app.dynamic ? ON_IT : ELSEWHERE;
  if (document.hidden || (!app.dynamic && !model.ready) || Date.now() - last < every) return;
  last = Date.now();
  loadDynamic().catch(() => { /* the next round asks again */ });
}

setInterval(tick, 5 * SECOND);
document.addEventListener("visibilitychange", tick);
// The files are part of it: what is saved in one shows here too.
onChange((why) => {
  const now = (why === "load" && app.dynamic) || (why === "saved" && model.ready);
  if (now) { last = 0; tick(); }
});
$("#tank-open").addEventListener("click", () => open.tank());
last = Date.now();
loadDynamic().catch(() => { /* the next round asks again */ });

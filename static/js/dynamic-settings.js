/* Settings > Dynamic: how much the Dynamic Dashboard does by itself, when it asks,
 * and where else it says so. Each choice is kept at once. */
import { api } from "./api.js";
import { $, $$, plural, setText } from "./dom.js";
import { loadDynamic, model, open, setModel } from "./dynamic.js";
import { toastError } from "./toast.js";

const CHOICES = ["additions", "changes", "notify_format", "detail"];
const TYPED = ["missing_minutes", "stopped_days", "quiet_days", "notify_url"];
const typed = (key) => $(`#dyn-set-${key}`);

function draw() {
  const { options, machines, ready } = model;
  CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => { radio.checked = radio.value === options[key]; }));
  TYPED.forEach((key) => { if (document.activeElement !== typed(key)) typed(key).value = options[key] ?? ""; });
  typed("links").checked = !!options.links;
  const silent = machines.filter((each) => each.ok === false).length;
  const said = `${plural(machines.length, "machine")} asked every minute${silent ? `, ${silent} not answering` : ""}.`;
  setText($("#dyn-set-summary"), ready ? said : "Not set up yet: the machines to ask, the sections, and where each app goes.");
}

const change = (body) => api("/api/dynamic/options", { body }).then(setModel).then(draw).catch((err) => { toastError(err); draw(); });

export function drawDynamicSettings() {
  draw();
  loadDynamic().then(draw).catch(toastError);
}

CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => radio.addEventListener("change", () => change({ [key]: radio.value }))));
TYPED.forEach((key) => typed(key).addEventListener("change", () => change({ [key]: typed(key).value.trim() })));
typed("links").addEventListener("change", (e) => change({ links: e.target.checked }));
$("#dyn-set-open").addEventListener("click", () => { $("#settings").close(); open.setup(); });

/* Settings > Machines, with the machines (machines.js), and Settings >
 * Notifications: when to ask, and which other app to send them to. Both are drawn
 * from what the server says of the machines; each choice is kept at once. */
import { api } from "./api.js";
import { $, $$, plural, setText } from "./dom.js";
import { loadSetup, onData } from "./found-data.js";
import { model, setModel } from "./found.js";
import "./machines.js";
import { toastError } from "./toast.js";

const CHOICES = ["notify_format"];
const TYPED = ["missing_minutes", "stopped_days", "quiet_days", "notify_url"];
const typed = (key) => $(`#dyn-set-${key}`);

function draw() {
  const { options, machines } = model;
  CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => { radio.checked = radio.value === options[key]; }));
  TYPED.forEach((key) => { if (document.activeElement !== typed(key)) typed(key).value = options[key] ?? ""; });
  typed("links").checked = !!options.links;
  typed("quiet_days").disabled = !options.links;
  const silent = machines.filter((each) => each.ok === false).length;
  const said = `${plural(machines.length, "machine")} connected${silent ? `, ${silent} not answering` : ""}`;
  setText($("#dyn-set-summary"), said);
}

const change = (body) => api("/api/dynamic/options", { body }).then(setModel).then(draw).catch((err) => { toastError(err); draw(); });

export function drawFoundSettings() {
  draw();
  loadSetup().catch(toastError);
}

onData(draw);
CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => radio.addEventListener("change", () => change({ [key]: radio.value }))));
TYPED.forEach((key) => typed(key).addEventListener("change", () => change({ [key]: typed(key).value.trim() })));
typed("links").addEventListener("change", (e) => change({ links: e.target.checked }));

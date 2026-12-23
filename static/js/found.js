/* What was found on the machines and the network, as the server has it: each
 * entry of services.yaml with the container or device it is and how that is
 * doing, and how much waits in Notifications. Asked again now and then, so the bar
 * can say when something new waits. */
import { api } from "./api.js";
import { $, plural } from "./dom.js";
import { onLinked } from "./place.js";
import { changed } from "./store.js";
import { toast, toastError } from "./toast.js";

const SECOND = 1000;
const EVERY = 60 * SECOND;

export let model = { entries: [], waiting: 0, machines: [], options: {} };
let asked = 0;
let heard = false;

// What other parts do when asked from here: each puts its own in.
export const open = { tank: () => {} };

// The machine a container is on, by its name; the one Tiles is on is this machine.
export const machineOf = (found) => (found.machine === "local" ? "this machine" : found.where);

export const IP = /^\d{1,3}(\.\d{1,3}){3}$/;

// The port of an address at this host: its own, or the one its scheme implies.
function portAt(href, host) {
  try {
    const url = new URL(href);
    if (url.hostname !== host) return "";
    return url.port || (url.protocol === "https:" ? "443" : "80");
  } catch { return ""; }
}

// The IP address it answers at: a device's own, or that of the machine a container is on.
export function ipOf(found) {
  const machine = model.machines.find((each) => each.id === found.machine);
  return found.ip || (machine && machine.ip) || "";
}

// With the port of its page when it has one: the one a container publishes.
// "10.0.0.5:8989", "10.0.0.5", or "" when no IP address is known.
export function ipAndPortOf(found) {
  const ip = ipOf(found);
  const port = ip && (found.published || portAt(found.href, ip));
  return port ? `${ip}:${port}` : ip;
}

function ipAndPort(found) {
  const at = ipAndPortOf(found);
  return [at.includes(":") ? "IP and port" : "IP", at];
}

// What it is called where it runs: a container by its own name.
export const calledOf = (found) => found.container || found.name;

// What a toast says once an entry is matched to something found: the container with
// its IP address and port, "Immich is matched to ix-immich-server-1 (10.0.1.4:30041)",
// or the device with its IP address, "Haswell is matched to Haswell (10.0.1.4)".
export function matchedWords(name, found) {
  const device = found.source === "device";
  const at = device ? ipOf(found) : ipAndPortOf(found);
  return `${name} is matched to ${calledOf(found)}` + (at ? ` (${at})` : "");
}

// What something found is and where, a line each, as the panel and Peek say it:
// Container, Host and IP, or Device, Network and IP. [[label, value], ...], the
// last value empty when no IP address is known.
export function factsOf(found) {
  const device = found.source === "device";
  const host = found.machine === "local" ? "This machine" : found.where;
  return [
    [device ? "Device" : "Container", calledOf(found)],
    [device ? "Network" : "Host", device ? found.network || "Your network" : host],
    ipAndPort(found),
  ];
}

// Where something found is: the machine a container is on, or the network a device is.
export const whereIs = (found) => `on ${found.source === "device" ? found.network || "your network" : machineOf(found)}`;

// The entry of services.yaml in this group by this name, as the server last saw it.
export const entryOf = (group, name) => model.entries.find((each) => each.group === group && each.name === name) || null;

const waitingWords = (n) => `${plural(n, "notification")} waiting for you`;

// A dot on Notifications while anything waits for you.
function drawBar() {
  const button = $("#tank-open");
  $("#tank-dot").hidden = !model.waiting;
  button.title = model.waiting ? `Notifications: ${waitingWords(model.waiting)}` : "Notifications";
  button.setAttribute("aria-label", button.title);
}

// The newest answer wins. More waiting than before is said once.
export function setModel(found) {
  const more = heard && found.waiting > model.waiting;
  model = found;
  heard = true;
  drawBar();
  changed("found");
  if (more && !$("#tank").classList.contains("is-open")) toast(waitingWords(found.waiting), { action: "View", run: () => open.tank() });
  return found;
}

// A choice about an entry sent to the server, and what follows from it taken back.
export const tell = (url, body) => api(url, { body }).then(() => api("/api/dynamic")).then(setModel).catch(toastError);

export async function loadFound() {
  const mine = ++asked;
  const found = await api("/api/dynamic");
  if (mine === asked) setModel(found);
  return model;
}

let last = 0;
function tick() {
  if (document.hidden || Date.now() - last < EVERY) return;
  last = Date.now();
  loadFound().catch(() => { /* the next round asks again */ });
}

setInterval(tick, 5 * SECOND);
document.addEventListener("visibilitychange", tick);
// What is saved in the file may now be one of the things found, once the server
// has been told which (place.js).
onLinked(() => { last = 0; tick(); });
last = Date.now();
loadFound().catch(() => { /* the next round asks again */ });

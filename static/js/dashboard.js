/* The dashboard: every service or bookmark as a link (dash-sides.js), and whether it is up.
 * What moves on it by itself is live.js. */
import { matches } from "./board.js";
import { config, onConfig, onStyle } from "./dashboard-config.js";
import { wear } from "./dashboard-style.js";
import { dashPeeks } from "./dash-peek.js";
import { drawSides, isShown, onDash } from "./dash-sides.js";
import { drawCell, forgetCells, markSelected, NAMES } from "./dash-tile.js";
import { $, h, lightUp, setChildren, setText } from "./dom.js";
import { entryOf } from "./found.js";
import { paint } from "./icon-render.js";
import { isNested, isPlain } from "./kinds.js";
import { keepLevel } from "./level.js";
import { checkAgain } from "./recheck.js";
import { app, onChange, show, showSide } from "./store.js";
import { setFilter } from "./topbar.js";

const grid = $("#dash-groups");
const search = $("#search");
let status = null;
let tiles = [];         // { el, cell, item, checks, section }
const sections = new Map();   // group id -> element, until the layout changes
let onlyDown = false;   // the count of them has been pressed

// ————— One link —————

// What status calls each thing a service asks to have checked (probes.py).
const checksOf = (c) => [
  c.ping && ["ping", String(c.ping)],
  c.siteMonitor && ["site", String(c.siteMonitor)],
  c.container && ["container", `${c.server || ""}/${c.container}`],
].filter(Boolean);

function makeTile(key, item, section, fresh) {
  const cell = drawCell(key, item, section.dataset.kind, fresh);
  // A bookmark that was a service may still say what to check; nothing asks it.
  const checks = section.dataset.kind === "services" && isPlain(item) ? checksOf(item.config) : [];
  tiles.push({ el: cell.firstChild, cell, item, checks, section });
  return cell;
}

// An entry that holds a list is a group of its own, inside this one.
const inside = (item) => item.config.flatMap((each) => Object.entries(each || {}).map(([name, value]) => ({ name, config: value })));

const makeLinks = (items, section, marks, within = "") => items.map((item, i) => {
  const key = item.id || `${within}/${i}`;
  return isNested(item)
    ? h("div", { class: "dash-nested" }, h("h3", {}, item.name), makeLinks(inside(item), section, marks, key))
    : makeTile(key, item, section, marks.has(item.id));
});

// ————— All of them —————

// Those settings.yaml lays out, in its order; then the rest in theirs.
export function inOrder(groups) {
  const place = new Map(config.layout.groups.map((g, i) => [g.name, i]));
  const rank = (g) => place.get(g.name) ?? Infinity;
  return groups.map((g, i) => [g, i]).sort(([a, i], [b, j]) => (rank(a) === rank(b) ? i - j : rank(a) - rank(b))).map(([g]) => g);
}

function makeHead(group, shape, names) {
  if (shape.header === false) return null;
  const plate = shape.icon && h("span", { class: "plate" });
  if (plate) paint(plate, shape.icon, group.name.slice(0, 1));
  return h("h2", { class: `dash-name ${names.head}` }, plate, group.name);
}

function makeGroup(group, kind) {
  const shape = config.layout.groups.find((g) => g.name === group.name) || {};
  const look = [shape.row && "is-row", shape.iconsOnly && "is-icons"].filter(Boolean).join(" ");
  const section = h("section", { class: `dash-group ${NAMES[kind].group} ${look}`, dataset: { gid: group.id, kind } });
  if (shape.row) section.style.setProperty("--columns", shape.columns);
  section.append(...[makeHead(group, shape, NAMES[kind]), h("div", { class: "dash-tiles" })].filter(Boolean));
  section.dataset.name = group.name;
  sections.set(group.id, section);
  return section;
}

function drawGroup(group) {
  const kind = app.docs.bookmarks.groups.includes(group) ? "bookmarks" : "services";
  const was = sections.get(group.id);
  const section = was && was.dataset.name === group.name ? was : makeGroup(group, kind);
  setChildren($(".dash-tiles", section), makeLinks(group.items, section, app.docs[kind].changes().items));
  return section;
}

function draw() {
  tiles = [];
  const { services, bookmarks } = app.docs;
  const filled = () => inOrder([...services.groups, ...bookmarks.groups].filter(onDash));
  const groups = filled();
  setChildren(grid, groups.map(drawGroup));
  for (const id of sections.keys()) if (!groups.some((g) => g.id === id)) sections.delete(id);
  forgetCells(new Set(tiles.map(({ cell }) => cell)));
  markSelected();
  keepLevel();
  setText($("#dash-title"), config.title || "Dashboard");
  $("#dash-title").hidden = !config.heading;
  document.title = config.title || "Dashboard, Tiles";
  search.placeholder = config.engine ? `Find, or search ${config.engine.name}` : "Find";
  drawFound();
  drawStatus();
}

// ————— Finding —————

const webSearch = () => config.engine && window.open(config.engine.url + encodeURIComponent(app.filter), config.target, "noopener");
const firstLink = () => tiles.find(({ el }) => !el.hidden && el.href);

function blank() {
  if (!app.filter) {
    return h("div", { class: "blank" }, h("h2", {}, "Nothing on the dashboard yet"), h("p", {}, "Services and bookmarks show up here once you add some."),
      h("button", { class: "btn btn--primary", onclick: () => show("services") }, "Add services"));
  }
  return h("div", { class: "blank" }, h("h2", {}, `Nothing here matches “${app.filter}”`),
    config.engine && h("button", { class: "btn btn--primary", onclick: webSearch }, `Search ${config.engine.name}`));
}

function drawFound() {
  const here = (tile) => isShown(tile.section.dataset.kind) && matches(tile.item) && (!onlyDown || tile.down);
  tiles.forEach((tile) => { tile.cell.hidden = tile.el.hidden = !here(tile); });
  drawSides();
  [...grid.children].forEach((section) => { section.hidden = !tiles.some((t) => t.section === section && !t.el.hidden); });
  grid.querySelectorAll(".blank").forEach((el) => el.remove());
  if (!tiles.some(({ el }) => !el.hidden)) grid.append(blank());
}

search.addEventListener("keydown", (e) => {
  if (!app.dashboard || !["Enter", "ArrowDown"].includes(e.key)) return;
  const first = firstLink();
  e.preventDefault();
  if (e.key === "ArrowDown") { if (first) first.el.focus(); } else if (first && app.filter) first.el.click();
  else if (app.filter) webSearch();
});

// Lit up, from Notifications: shown again first if what is found, only what is down
// or the other side hid it.
export function reveal(id) {
  const tile = tiles.find((each) => each.item.id === id);
  if (!tile) return;
  if (!matches(tile.item)) setFilter("");
  if (onlyDown && !tile.down) showDown(false);
  showSide(tile.section.dataset.kind);
  lightUp(tile.el);
}

// ————— Up or down —————

// What its container says of itself, unless its panel says not to show that, then
// each check the service asks for, in the panel's order.
const CHECKS = { ping: "Ping", device: "Ping", site: "Site monitor", container: "Container" };
const asked = (tile) => (status ? tile.checks.map(([kind, key]) => status[kind][key] && { ...status[kind][key], kind }).filter(Boolean) : []);
const entryFor = (tile) => (tile.section.dataset.kind === "services" && isPlain(tile.item) ? entryOf(tile.section.dataset.name, tile.item.name) : null);
// A container's own state, unless its panel says not to show that. A device's is
// in its ping's chip (orSeen).
function ownState(found) {
  if (!found || !found.found || found.found.source === "device" || found.show === false || found.state.up === null) return [];
  return [{ ...found.state, kind: "Container state" }];
}

// A ping of a device that doesn't answer falls back on whether Tiles sees the
// device on the network, by its MAC address: some devices never answer a ping.
function orSeen(ping, seen) {
  if (ping.up === true || seen.up === null || seen.up === undefined) return ping;
  const said = seen.up ? "but the device is on the network" : "and the device isn't seen on the network either";
  return { ...ping, up: seen.up, text: `${ping.text}, ${said}`, kind: "device" };
}

function answersFor(tile) {
  const found = entryFor(tile);
  const device = !!found && !!found.found && found.found.source === "device";
  const checks = asked(tile);
  const pings = checks.filter((a) => a.kind === "ping").map((a) => (device ? orSeen(a, found.state) : a));
  // Its own state first and the ping always last, at the far end: RUNNING, SITE UP, 1 MS.
  return [...ownState(found), ...checks.filter((a) => a.kind !== "ping"), ...pings];
}

// What each chip says, up and down: a ping says how fast, or Up in words, and Down.
// The reason is in the chip's title and in Peek.
const WORDS = {
  site: ["Site up", "Site down"],
  "Container state": ["Running", "Container down"],
  device: ["Online", "Down"],
};
function wordFor({ up, text, kind }) {
  const [yes, no] = WORDS[kind] || [null, "Down"];
  if (up === false) return no;
  if (up && yes) return yes;
  return up && config.style.status === "words" ? "Up" : text;
}

// Which check it is and what it answered, in its title, unless Peek says so already:
// two cards at once would cover each other.
const chipOf = (answer) => h("span", {
  class: `dash-chip${answer.up === true ? " is-up" : answer.up === false ? " is-down" : ""}`,
  title: config.peek ? null : `${CHECKS[answer.kind] || answer.kind}: ${answer.text}`,
}, wordFor(answer));

// Site up is left out when Settings says so; Site down always shows.
const shown = (answer) => config.siteUp !== false || answer.kind !== "site" || answer.up !== true;

// A chip for each answer; the link is down if any of them is.
function drawState(tile) {
  const answers = answersFor(tile).filter((a) => a.text);
  tile.down = answers.some((a) => a.up === false);
  tile.el.classList.toggle("is-down", tile.down);
  tile.el.classList.toggle("is-up", !tile.down && answers.some((a) => a.up === true));
  setChildren($(".dash-state", tile.el), answers.filter(shown).map(chipOf));
}

// How many are checked and which are down, for the figure at the top.
export function tally() {
  const checked = tiles.filter((t) => answersFor(t).some((a) => a.up !== null));
  return { checked: checked.length, down: checked.filter((t) => t.down).map((t) => t.item.name), alone: onlyDown };
}

// Show just those, which are services, or everything again.
export function showDown(on) {
  onlyDown = on && tiles.some((t) => t.down);
  if (onlyDown) showSide("services");
  drawFound();
}

function drawStatus() {
  if (!status) return;
  tiles.forEach(drawState);
  if (onlyDown) showDown(true);
}

export function setStatus(found) {
  status = found;
  drawStatus();
}

// Answers as they come in: each stays until a newer one takes its place.
export function addStatus(part) {
  if (!Object.values(part).some((answers) => Object.keys(answers).length)) return;
  status = { ...status };
  Object.entries(part).forEach(([kind, answers]) => { status[kind] = { ...status[kind], ...answers }; });
  drawStatus();
}

// All of it, in a card by the link the pointer rests on (dash-peek.js).
dashPeeks($("#dashboard"), (el) => {
  const tile = tiles.find((each) => each.cell === el);
  if (!tile) return null;
  const entry = entryFor(tile);
  const checked = tile.section.dataset.kind === "services";
  const recheck = checked && isPlain(tile.item)
    ? () => checkAgain({ group: tile.section.dataset.name, name: tile.item.name, found: entry && entry.found })
    : null;
  return { item: tile.item, name: $(".dash-label", el).textContent, status, checked, entry, recheck };
});

onConfig(() => {
  sections.clear();
  if (app.dashboard) draw();
});
onStyle((style) => {
  wear(style);
  drawStatus();
});
onChange((why) => {
  if (why === "load") wear(config.style);
  if (!app.dashboard) return;
  if (["load", "edit", "history", "saved", "held"].includes(why)) draw();
  if (why === "found") drawStatus();
  if (why === "side" && app.kind !== "services") onlyDown = false;
  if (why === "select") markSelected();
  if (["select", "side", "filter"].includes(why)) drawFound();
});

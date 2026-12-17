/* Notifications, a panel on the right: what was found on the machines and the
 * network that isn't in services.yaml, waiting to be put in a group, matched to an
 * entry that is nothing found yet, or ignored;
 * changes to the entries, made or waiting to be; and what would take an entry out
 * of the file, which always waits for you. Any of them can be dismissed, which
 * never changes the file. What the server writes to services.yaml, the page then
 * takes (save.js, catchUp). */
import { api } from "./api.js";
import { matches, tileOf } from "./board.js";
import { reveal } from "./dashboard.js";
import { $, h, lightUp, svg } from "./dom.js";
import { loadFound, model, open } from "./found.js";
import { entryMenu } from "./match.js";
import { openMenu } from "./menu.js";
import { slidePanel } from "./panel.js";
import { groups, itemOf, placeFound } from "./place.js";
import { catchUp } from "./save.js";
import { openSettings } from "./settings.js";
import { claim, side } from "./sides.js";
import { app, editItem, onChange, show } from "./store.js";
import { toast, toastError } from "./toast.js";
import { setFilter } from "./topbar.js";

const panel = $("#tank");
const bell = $("#tank-open");
const body = $("#tank-body");

const isOpen = () => panel.classList.contains("is-open");
const changesFile = (action) => ["fix", "undo", "remove"].includes(action);

// Every change to the list answers with the list as it now is.
async function ask(url, options, after) {
  try {
    draw(await api(url, options));
    if (after) await after();
  } catch (err) {
    toastError(err);
  }
  loadFound().catch(toastError);
}

// Matched to an entry: it is that entry's tile now, which the list can go to.
async function matched() {
  await loadFound().catch(toastError);
  api("/api/dynamic/tank").then(draw).catch(toastError);
}

const decide = (item, action) => ask(`/api/dynamic/tank/${item.id}`, { body: { action } }, changesFile(action) && catchUp);
const dismiss = (item) => ask(`/api/dynamic/tank/${item.id}`, { method: "DELETE" });
const clearDone = () => ask("/api/dynamic/tank", { method: "DELETE" });

// Where a list opens from a notification: out of the panel, level with the
// notification, its triangle's point on the panel's edge.
function besideOf(button) {
  const { top, height } = button.closest(".tank-item").getBoundingClientRect();
  return { left: panel.getBoundingClientRect().left, top, width: 0, height };
}

// Into a group, then the panel is open on it, to be named and given an icon as wanted.
function placeIn(item, button) {
  const run = (group) => async () => {
    try {
      const made = await placeFound(item.key, group.id);
      editItem("services", made.id);
      toast(`Added ${made.name} to ${group.name}`);
    } catch (err) {
      toastError(err);
    }
    loadFound().catch(toastError);
  };
  const into = groups();
  if (!into.length) toast("services.yaml has no sections yet. Add one first.", { error: true });
  else {
    const entries = into.map((group) => ({ label: group.name || "Untitled section", run: run(group) }));
    openMenu(button, entries, { align: "start", find: "Find the section", beside: besideOf(button) });
  }
}

const when = (at) => new Date(at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
const look = (action, first) => (action.danger ? "btn--danger" : first ? "btn--main" : "");

// The entry an item is about, as it is in services.yaml now; none once it is gone.
function entryIn(item) {
  const where = item.static || model.entries.find((each) => each.found && each.found.key === item.key);
  return where ? itemOf(where) : null;
}

// To its tile, lit up where it is: the panel stays open for the next one.
function goTo(entry) {
  if (app.dashboard) {
    reveal(entry.id);
    return;
  }
  if (app.kind !== "services") show("services");
  if (!matches(entry)) setFilter("");
  const el = tileOf(entry.id);
  if (el) lightUp(el);
}

function goButton(item) {
  if (item.kind === "machine") {
    return h("button", { type: "button", class: "btn btn--small", onclick: () => openSettings("machines") }, "Go to machine");
  }
  const entry = entryIn(item);
  return entry && h("button", { type: "button", class: "btn btn--small", onclick: () => goTo(entry) }, "Go to tile");
}

function buttons(item) {
  const own = item.actions.map((action, i) =>
    h("button", { type: "button", class: `btn btn--small ${look(action, !i && item.kind !== "found")}`, onclick: () => decide(item, action.id) }, action.label));
  const go = goButton(item);
  if (go) own.push(go);
  if (item.kind !== "found" || !item.waiting) return own;
  const add = h("button", { type: "button", class: "btn btn--small btn--main", "aria-haspopup": "menu" }, "Add to a group");
  add.addEventListener("click", () => placeIn(item, add));
  const match = h("button", { type: "button", class: "btn btn--small", "aria-haspopup": "menu" }, "Match to a service");
  match.addEventListener("click", () => entryMenu(match, item, besideOf(match), matched));
  return [add, match, ...own];
}

function row(item) {
  const actions = buttons(item);
  return h("li", { class: "tank-item", dataset: { kind: item.kind } },
    h("div", { class: "tank-words" }, h("strong", {}, item.title), h("p", {}, item.text),
      item.facts.length > 0 && h("p", { class: "tank-facts" }, item.facts.join(" · ")),
      h("span", { class: "note" }, [item.outcome, when(item.at)].filter(Boolean).join(", "))),
    h("button", { type: "button", class: "iconbtn iconbtn--small tank-dismiss", "aria-label": `Dismiss: ${item.title}`, title: "Dismiss", onclick: () => dismiss(item) }, svg("close")),
    actions.length > 0 && h("div", { class: "tank-actions" }, actions));
}


// With no machine yet, the way to one.
function start() {
  if (model.machines.length) return null;
  return h("div", { class: "tank-item tank-start" },
    h("div", { class: "tank-words" }, h("strong", {}, "No machines yet"),
      h("p", {}, "Connect your machines to find the containers that run on them, and the devices on their networks.")),
    h("div", { class: "tank-actions" }, h("button", { type: "button", class: "btn btn--small btn--main", onclick: () => openSettings("machines") }, "Connect")));
}

function draw({ waiting, done }) {
  body.replaceChildren(...[
    start(),
    // With nothing waiting, nothing is said about it.
    waiting.length > 0 && h("div", { class: "tank-head" }, h("h3", { class: "quiet-title" }, "Waiting for you")),
    waiting.length > 0 && h("ul", { class: "tank-list", id: "tank-waiting" }, waiting.map(row)),
    done.length > 0 && h("div", { class: "tank-head" }, h("h3", { class: "quiet-title" }, "Done"),
      h("button", { type: "button", class: "textlink note", id: "tank-clear", onclick: clearDone }, "Clear all")),
    done.length > 0 && h("ul", { class: "tank-list", id: "tank-done" }, done.map(row)),
  ].filter(Boolean));
}

// One panel on the right at a time (sides.js).
function setOpen(on) {
  if (on) {
    claim("notifications");
    api("/api/dynamic/tank").then(draw).catch(toastError);
  }
  if (on === isOpen()) return;
  slidePanel(panel, on, null);
  bell.setAttribute("aria-pressed", String(on));
}

open.tank = () => setOpen(true);
side("notifications", () => setOpen(false));
onChange(() => { if (app.selected && isOpen()) setOpen(false); });
bell.addEventListener("click", () => setOpen(!isOpen()));
$("#tank-close").addEventListener("click", () => setOpen(false));

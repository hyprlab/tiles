/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, where it answers, how it is doing, whether it follows it when
 * it moves (never while Update matched services automatically is off, in
 * Settings > Notifications: each move waits there to be agreed to), whether
 * Notifications tells you about it (always, while it follows it: the switch is on
 * and can't be changed until Follow is off), a way to say it is something else, and
 * one to remove the match, asked about first; for one that is nothing found, a way to say what it is, and, with a site
 * monitor, whether Notifications tells you when that stops answering. A service
 * not saved yet can be said to be something found too, which fills in what it
 * left empty; the server is told, with both switches, once it is saved (place.js). */
import { api } from "./api.js";
import { $, setText } from "./dom.js";
import { editDraft, neverSaved } from "./drafts.js";
import { entryOf, factsOf, model, tell } from "./found.js";
import { isPlain } from "./kinds.js";
import { matchMenu, pickFound } from "./match.js";
import { askRemoval, matching } from "./match-address.js";
import { chooseFor, madeFrom, matchOf, matchTo } from "./place.js";
import { app, changed, onChange, selected } from "./store.js";

const box = $("#found-link");
const FOLLOW_TIP = $("#found-keep-row").dataset.tip;
const OFF_TIP = "Turn on Update matched services automatically in Settings > Notifications to use this.";
let shown = null;   // the entry drawn, as the server has it
let alone = null;   // or the entry that is nothing found
let added = null;   // or the id of a service not saved yet

// An entry that is nothing found can be said to be something, once a machine is asked.
const unmatched = (row) => (row && !row.found && model.machines.length ? row : null);

// What it is, where it is, and how it is doing, a line each.
function drawFacts(found, state) {
  const [[kind, name], [whereKind, where], [ipKind, ip]] = factsOf(found);
  setText($("#found-kind"), kind);
  setText($("#found-name"), name);
  setText($("#found-where-kind"), whereKind);
  setText($("#found-where"), where);
  setText($("#found-ip-kind"), ipKind);
  setText($("#found-ip"), ip);
  $("#found-ip").hidden = $("#found-ip-kind").hidden = !ip;
  setText($("#found-state"), state.text || "Not known yet");
  $("#found-dot").dataset.up = state.up === null || state.up === undefined ? "" : String(state.up);
}

// What a service not saved yet is to be, as the server lists it, when it was put
// in a group from Found services or Notifications and so came with only its key.
async function lookUp(match) {
  match.asked = true;
  const setup = await api("/api/dynamic/setup").catch(() => ({ unplaced: [] }));
  match.found = setup.unplaced.find((each) => each.key === match.key) || null;
  if (match.found) draw();
}

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const plain = !!at && isPlain(at.item);
  added = plain && neverSaved(at.item.id) ? at.item.id : null;
  const row = plain && !added ? entryOf(at.group.name, at.item.name) : null;
  shown = row && row.found ? row : null;
  alone = unmatched(row);
  drawNone(at);
  drawLinked(shown || linkedOf(added));
}

// What a service not saved yet is to be, drawn as an entry the server has is.
function linkedOf(id) {
  const match = id && matchOf(id);
  if (!match) return null;
  if (!match.found && !match.asked) lookUp(match);
  return match.found ? { ...match, state: match.found.state || {} } : null;
}

function drawNone(at) {
  const free = added && !matchOf(added) && model.machines.length;
  $("#found-none").hidden = !(alone || free);
  $("#found-quiet-row").hidden = !(alone && at.item.config.siteMonitor);
  if (alone) $("#found-quiet").checked = alone.notify !== false;
}

function drawLinked(linked) {
  box.hidden = !linked;
  if (!linked) return;
  const { found, state, keep, notify } = linked;
  drawFacts(found, state);
  drawFollow(keep, notify !== false);
}

// Off for every entry while Update matched services automatically is off.
function drawFollow(keep, notify) {
  const auto = !!model.options.follow;
  $("#found-keep").checked = keep && auto;
  $("#found-keep").disabled = !auto;
  $("#found-keep-row").dataset.tip = auto ? FOLLOW_TIP : OFF_TIP;
  following(keep && auto, notify);
}

// While it follows what it is, Notifications is on and stays on: Tiles tells you
// each time it changes the entry. Turning Follow off leaves it on, to be changed.
function following(keep, notify) {
  $("#found-notify").checked = keep || notify;
  $("#found-notify").disabled = keep;
}

// A service not saved yet is this, found: what it left empty is filled in from it.
// made: what an entry made from it would be; change: what of its address to update.
function chose(id, found, change, made) {
  if (app.selected !== id) return;
  matchTo(id, found);
  editDraft(`${id}:match`, () => {
    const { item } = selected();
    if (!item.name.trim()) item.name = made.name;
    item.config = { ...made.config, ...item.config, ...change };
  });
  changed("history");   // the fields show it
}

const choiceFor = (id) => (found, owner) => matching(id, found,
  (change, made) => chose(id, found, change, made),
  { fill: () => madeFrom(found.key, { again: true, icon: !app.docs.services.find(id).item.config.icon }), before: (matchOf(id) || {}).found, owner });

$("#found-keep").addEventListener("change", (e) => {
  if (!shown && !added) return;
  following(e.target.checked, $("#found-notify").checked);
  if (added) chooseFor(added, { keep: e.target.checked, notify: $("#found-notify").checked });
  else tell("/api/dynamic/keep", { entry: shown.key, keep: e.target.checked });
});
$("#found-notify").addEventListener("change", (e) => {
  if (added) chooseFor(added, { notify: e.target.checked });
  else if (shown) tell("/api/dynamic/notify", { entry: shown.key, notify: e.target.checked });
});
$("#found-unlink").addEventListener("click", (e) => {
  const id = added;
  if (id) askRemoval(e.currentTarget, id, matchOf(id).found, () => { matchTo(id, null); draw(); });
  else if (shown) {
    const { key, found } = shown;
    askRemoval(e.currentTarget, app.selected, found, () => tell("/api/dynamic/unlink", { entry: key }));
  }
});
onChange((why) => { if (["select", "edit", "found", "load", "saved", "history"].includes(why)) draw(); });
$("#found-quiet").addEventListener("change", (e) => alone && tell("/api/dynamic/notify", { entry: alone.key, notify: e.target.checked }));
// Leaving a field may say what is wrong over the button, which moves it: not between
// the press and the click, which would then miss it.
for (const button of [$("#found-match"), $("#found-rematch"), $("#found-unlink")]) button.addEventListener("mousedown", (e) => e.preventDefault());
for (const button of [$("#found-match"), $("#found-rematch")]) {
  button.addEventListener("click", () => {
    button.focus();
    if (added) pickFound(button, added, choiceFor(added));
    else if (alone || shown) matchMenu(button, alone || shown, app.selected);
  });
}

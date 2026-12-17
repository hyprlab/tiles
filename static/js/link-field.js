/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, how it is doing, whether it follows it when
 * it moves (never while Update matched services automatically is off, in
 * Settings > Notifications: each move waits there to be agreed to), whether Notifications tells you about it (always, while it follows
 * it: the switch is on and can't be changed until Follow is off), and a way to say
 * it isn't that at all; for one that is nothing found, a way to say what it is,
 * and, with a site monitor, whether Notifications tells you when that stops answering. */
import { $, setText } from "./dom.js";
import { entryOf, factsOf, model, tell } from "./found.js";
import { isPlain } from "./kinds.js";
import { matchMenu } from "./match.js";
import { app, onChange, selected } from "./store.js";

const box = $("#found-link");
const FOLLOW_TIP = $("#found-keep-row").dataset.tip;
const OFF_TIP = "Turn on Update matched services automatically in Settings > Notifications to use this.";
let shown = null;   // the entry drawn, as the server has it
let alone = null;   // or the entry that is nothing found

// An entry that is nothing found can be said to be something, once a machine is asked.
const unmatched = (row) => (row && !row.found && model.machines.length ? row : null);

// What it is, where it is, and how it is doing, a line each.
function drawFacts(found, state) {
  const [[kind, name], [whereKind, where]] = factsOf(found);
  setText($("#found-kind"), kind);
  setText($("#found-name"), name);
  setText($("#found-where-kind"), whereKind);
  setText($("#found-where"), where);
  setText($("#found-state"), state.text || "Not known yet");
}

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const row = at && isPlain(at.item) ? entryOf(at.group.name, at.item.name) : null;
  shown = row && row.found ? row : null;
  box.hidden = !shown;
  alone = unmatched(row);
  $("#found-none").hidden = !alone;
  $("#found-quiet-row").hidden = !(alone && at.item.config.siteMonitor);
  if (alone) $("#found-quiet").checked = alone.notify !== false;
  if (!shown) return;
  const { found, state, keep, notify } = shown;
  drawFacts(found, state);
  $("#found-dot").dataset.up = state.up === null ? "" : String(state.up);
  drawFollow(keep, notify !== false);
  setText($("#found-unlink"), `It isn't ${found.name}`);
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

$("#found-keep").addEventListener("change", (e) => {
  if (!shown) return;
  following(e.target.checked, $("#found-notify").checked);
  tell("/api/dynamic/keep", { entry: shown.key, keep: e.target.checked });
});
$("#found-notify").addEventListener("change", (e) => shown && tell("/api/dynamic/notify", { entry: shown.key, notify: e.target.checked }));
$("#found-unlink").addEventListener("click", () => shown && tell("/api/dynamic/unlink", { entry: shown.key }));
onChange((why) => { if (["select", "edit", "found", "load", "saved", "history"].includes(why)) draw(); });
$("#found-quiet").addEventListener("change", (e) => alone && tell("/api/dynamic/notify", { entry: alone.key, notify: e.target.checked }));
$("#found-match").addEventListener("click", (e) => alone && matchMenu(e.currentTarget, alone));

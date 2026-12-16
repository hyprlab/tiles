/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, how it is doing, whether it follows it when
 * it moves, whether Notifications tells you about it (always, while it follows
 * it: the switch is on and can't be changed until Follow is off), and a way to say
 * it isn't that at all; for one that is nothing found, a way to say what it is. */
import { $, setText } from "./dom.js";
import { entryOf, model, tell } from "./found.js";
import { isPlain } from "./kinds.js";
import { matchMenu } from "./match.js";
import { app, onChange, selected } from "./store.js";

const box = $("#found-link");
let shown = null;   // the entry drawn, as the server has it
let alone = null;   // or the entry that is nothing found

// An entry that is nothing found can be said to be something, once a machine is asked.
const unmatched = (row) => (row && !row.found && model.machines.length ? row : null);

// What it is, where it is, and how it is doing, a line each.
function drawFacts(found, state) {
  const device = found.source === "device";
  const host = found.machine === "local" ? "This machine" : found.where;
  setText($("#found-kind"), device ? "Device" : "Container");
  setText($("#found-name"), found.container || found.name);
  setText($("#found-where-kind"), device ? "Network" : "Host");
  setText($("#found-where"), device ? found.network || "Your network" : host);
  setText($("#found-state"), state.text || "Not known yet");
}

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const row = at && isPlain(at.item) ? entryOf(at.group.name, at.item.name) : null;
  shown = row && row.found ? row : null;
  box.hidden = !shown;
  alone = unmatched(row);
  $("#found-none").hidden = !alone;
  if (!shown) return;
  const { found, state, keep, notify } = shown;
  drawFacts(found, state);
  $("#found-dot").dataset.up = state.up === null ? "" : String(state.up);
  $("#found-keep").checked = keep;
  following(keep, notify !== false);
  setText($("#found-unlink"), `It isn't ${found.name}`);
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
onChange((why) => { if (["select", "found", "load", "saved", "history"].includes(why)) draw(); });
$("#found-match").addEventListener("click", (e) => alone && matchMenu(e.currentTarget, alone));

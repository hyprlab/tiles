/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, how it is doing, whether it is kept up to
 * date with it, and a way to say it isn't that at all; for one that is nothing
 * found, a way to say what it is, and whether Tiles visits its address. */
import { api } from "./api.js";
import { $, setText } from "./dom.js";
import { entryOf, model, setModel } from "./found.js";
import { isPlain } from "./kinds.js";
import { matchMenu } from "./match.js";
import { app, onChange, selected } from "./store.js";
import { toastError } from "./toast.js";

const box = $("#found-link");
let shown = null;   // the entry drawn, as the server has it
let alone = null;   // or the entry that is nothing found
let checked = null; // the entry whose address Tiles may visit

// An entry that is nothing found can be said to be something, once a machine is asked.
const unmatched = (row) => (row && !row.found && model.machines.length ? row : null);

// Whether its address is visited, and what it said last.
function drawCheck(row) {
  checked = row && row.checked !== null ? row : null;
  $("#address-check").hidden = !checked;
  if (!checked) return;
  $("#f-address-check").checked = row.checked;
  const last = row.checked && row.state.detail ? ` Last time: ${row.state.detail}.` : "";
  setText($("#address-check-hint"), row.checked
    ? `Every five minutes. The dashboard says Running while it answers.${last}`
    : "Tiles doesn't visit it, or tell you when it stops answering.");
}

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const row = at && isPlain(at.item) ? entryOf(at.group.name, at.item.name) : null;
  drawCheck(row);
  shown = row && row.found ? row : null;
  box.hidden = !shown;
  alone = unmatched(row);
  $("#found-none").hidden = !alone;
  if (!shown) return;
  const { found, state, keep } = shown;
  setText($("#found-what"), `${found.name}, ${found.source === "device" ? "on your network" : `on ${found.where}`}${state.text ? `: ${state.text}` : ""}`);
  $("#found-dot").dataset.up = state.up === null ? "" : String(state.up);
  $("#found-keep").checked = keep;
  setText($("#found-unlink"), `It isn't ${found.name}`);
}

const send = (url, body) => api(url, { body }).then(() => api("/api/dynamic")).then(setModel).catch(toastError);

$("#found-keep").addEventListener("change", (e) => shown && send("/api/dynamic/keep", { entry: shown.key, keep: e.target.checked }));
$("#f-address-check").addEventListener("change", (e) => checked && send("/api/dynamic/check", { entry: checked.key, check: e.target.checked }));
$("#found-unlink").addEventListener("click", () => shown && send("/api/dynamic/unlink", { entry: shown.key }));
onChange((why) => { if (["select", "found", "load", "saved", "history"].includes(why)) draw(); });
$("#found-match").addEventListener("click", (e) => alone && matchMenu(e.currentTarget, alone));

/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, how it is doing, whether it is kept up to
 * date with it, and a way to say it isn't that at all. */
import { api } from "./api.js";
import { $, setText } from "./dom.js";
import { entryOf, setModel } from "./found.js";
import { isPlain } from "./kinds.js";
import { app, onChange, selected } from "./store.js";
import { toastError } from "./toast.js";

const box = $("#found-link");
let shown = null;   // the entry drawn, as the server has it

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const row = at && isPlain(at.item) ? entryOf(at.group.name, at.item.name) : null;
  shown = row && row.found ? row : null;
  box.hidden = !shown;
  if (!shown) return;
  const { found, state, keep } = shown;
  setText($("#found-what"), `${found.name}, ${found.source === "device" ? "on your network" : `on ${found.where}`}${state.text ? `: ${state.text}` : ""}`);
  $("#found-dot").dataset.up = state.up === null ? "" : String(state.up);
  $("#found-keep").checked = keep;
  setText($("#found-unlink"), `It isn't ${found.name}`);
}

const send = (url, body) => api(url, { body }).then(() => api("/api/dynamic")).then(setModel).catch(toastError);

$("#found-keep").addEventListener("change", (e) => shown && send("/api/dynamic/keep", { entry: shown.key, keep: e.target.checked }));
$("#found-unlink").addEventListener("click", () => shown && send("/api/dynamic/unlink", { entry: shown.key }));
onChange((why) => { if (["select", "found", "load", "saved", "history"].includes(why)) draw(); });

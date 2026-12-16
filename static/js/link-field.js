/* In the panel, for an entry of services.yaml that is a container or a device
 * found on the network: what it is, how it is doing, whether it follows it when
 * it moves, whether Notifications tells you about it (always, while it follows
 * it), and a way to say it isn't that at all; for one that is nothing found, a
 * way to say what it is. */
import { $, setText } from "./dom.js";
import { entryOf, model, tell, whereIs } from "./found.js";
import { isPlain } from "./kinds.js";
import { matchMenu } from "./match.js";
import { app, onChange, selected } from "./store.js";
import { toast } from "./toast.js";

const box = $("#found-link");
let shown = null;   // the entry drawn, as the server has it
let alone = null;   // or the entry that is nothing found

// An entry that is nothing found can be said to be something, once a machine is asked.
const unmatched = (row) => (row && !row.found && model.machines.length ? row : null);

function draw() {
  const at = app.kind === "services" ? selected() : null;
  const row = at && isPlain(at.item) ? entryOf(at.group.name, at.item.name) : null;
  shown = row && row.found ? row : null;
  box.hidden = !shown;
  alone = unmatched(row);
  $("#found-none").hidden = !alone;
  if (!shown) return;
  const { found, state, keep, notify } = shown;
  setText($("#found-what"), `${found.name}, ${whereIs(found)}${state.text ? `: ${state.text}` : ""}`);
  $("#found-dot").dataset.up = state.up === null ? "" : String(state.up);
  $("#found-keep").checked = keep;
  $("#found-notify").checked = notify !== false;
  setText($("#found-unlink"), `It isn't ${found.name}`);
}


$("#found-keep").addEventListener("change", (e) => {
  if (!shown) return;
  if (e.target.checked && shown.notify === false) toast("Notifications are on for it too: Tiles tells you each time it changes the entry.");
  tell("/api/dynamic/keep", { entry: shown.key, keep: e.target.checked });
});

// Not while it follows what it is: Tiles tells you each time it changes the entry.
$("#found-notify").addEventListener("change", (e) => {
  if (!shown) return;
  const entry = shown.key;
  if (!e.target.checked && shown.keep) {
    e.target.checked = true;
    toast("Notifications stay on while Follow it when it moves is on: Tiles tells you each time it changes the entry.", {
      action: "Turn off both",
      run: () => tell("/api/dynamic/keep", { entry, keep: false }).then(() => tell("/api/dynamic/notify", { entry, notify: false })),
    });
    return;
  }
  tell("/api/dynamic/notify", { entry, notify: e.target.checked });
});
$("#found-unlink").addEventListener("click", () => shown && tell("/api/dynamic/unlink", { entry: shown.key }));
onChange((why) => { if (["select", "found", "load", "saved", "history"].includes(why)) draw(); });
$("#found-match").addEventListener("click", (e) => alone && matchMenu(e.currentTarget, alone));

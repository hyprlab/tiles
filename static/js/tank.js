/* The bin: what was found on the machines and the network that isn't in
 * services.yaml, waiting to be put in a group or ignored; changes to the entries,
 * made or waiting to be; and what would take an entry out of the file, which
 * always waits for you. What the server writes to services.yaml, the page then
 * takes (save.js, catchUp). */
import { api } from "./api.js";
import { $, h } from "./dom.js";
import { openFound } from "./found-panel.js";
import { loadFound, model, open } from "./found.js";
import { openMenu } from "./menu.js";
import { groups, placeFound } from "./place.js";
import { catchUp } from "./save.js";
import { openSettings } from "./settings.js";
import { editItem } from "./store.js";
import { toast, toastError } from "./toast.js";

const dialog = $("#tank");
const body = $("#tank-body");
const NOTHING = "What is found on your machines and their networks, and what changes there, waits here until you say what to do about it.";

const changesFile = (action) => ["fix", "undo", "remove"].includes(action);

async function decide(item, action) {
  try {
    draw(await api(`/api/dynamic/tank/${item.id}`, { body: { action } }));
    if (changesFile(action)) await catchUp();
  } catch (err) {
    toastError(err);
  }
  loadFound().catch(toastError);
}

// Into a group, then the panel is open on it, to be named and given an icon as wanted.
function placeIn(item, button) {
  const run = (group) => async () => {
    try {
      const made = await placeFound(item.key, group.id);
      dialog.close();
      editItem("services", made.id);
      toast(`Added ${made.name} to ${group.name}`);
    } catch (err) {
      toastError(err);
    }
    loadFound().catch(toastError);
  };
  const into = groups();
  if (!into.length) toast("services.yaml has no sections yet. Add one first.", { error: true });
  else openMenu(button, into.map((group) => ({ label: group.name || "Untitled section", run: run(group) })));
}

const when = (at) => new Date(at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
const look = (action, first) => (action.danger ? "btn--danger" : first ? "btn--main" : "");

function buttons(item) {
  const own = item.actions.map((action, i) =>
    h("button", { type: "button", class: `btn btn--small ${look(action, !i && item.kind !== "found")}`, onclick: () => decide(item, action.id) }, action.label));
  if (item.kind !== "found" || !item.waiting) return own;
  const add = h("button", { type: "button", class: "btn btn--small btn--main", "aria-haspopup": "menu" }, "Add to a group");
  add.addEventListener("click", () => placeIn(item, add));
  return [add, ...own];
}

function row(item) {
  const actions = buttons(item);
  return h("li", { class: "tank-item", dataset: { kind: item.kind } },
    h("div", { class: "tank-words" }, h("strong", {}, item.title), h("p", {}, item.text),
      h("span", { class: "note" }, [item.outcome, when(item.at)].filter(Boolean).join(", "))),
    actions.length > 0 && h("div", { class: "tank-actions" }, actions));
}

// With no machine yet, the way to one.
function start() {
  if (model.machines.length) return null;
  return h("div", { class: "tank-item tank-start" },
    h("div", { class: "tank-words" }, h("strong", {}, "No machines yet"),
      h("p", {}, "Connect your machines to find the containers that run on them, and the devices on their networks.")),
    h("div", { class: "tank-actions" }, h("button", { type: "button", class: "btn btn--small btn--main", onclick: () => { dialog.close(); openSettings("machines"); } }, "Connect")));
}

function draw({ waiting, done }) {
  body.replaceChildren(...[
    start(),
    h("h3", { class: "quiet-title" }, waiting.length ? "Waiting for you" : "Nothing is waiting"),
    waiting.length ? h("ul", { class: "tank-list", id: "tank-waiting" }, waiting.map(row)) : h("p", { class: "text" }, NOTHING),
    done.length > 0 && h("h3", { class: "quiet-title" }, "Done"),
    done.length > 0 && h("ul", { class: "tank-list", id: "tank-done" }, done.map(row)),
  ].filter(Boolean));
}

open.tank = () => {
  if (!dialog.open) dialog.showModal();
  api("/api/dynamic/tank").then(draw).catch(toastError);
};
$("#tank-found").addEventListener("click", () => { dialog.close(); openFound(); });

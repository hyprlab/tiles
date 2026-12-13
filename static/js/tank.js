/* The holding tank: what changed on the machines. What only adds or corrects was
 * done, and is listed; what would remove something waits here for a decision. When
 * a decision changes services.yaml or bookmarks.yaml, it is an edit like any other:
 * saved by itself, backed up, and undone with Undo. */
import { api } from "./api.js";
import { $, h, plural } from "./dom.js";
import { loadDynamic, model, open } from "./dynamic.js";
import { isPlain } from "./kinds.js";
import { app, editFile, undo } from "./store.js";
import { toast, toastError } from "./toast.js";

const dialog = $("#tank");
const body = $("#tank-body");
const NOTHING = "When an app on your machines goes missing, stops or moves, it waits here until you say what to do about it. Nothing is removed before that.";

// Where an entry is in its file: { group, index }, or null for one that is gone
// or sits in a group inside a group.
function inFile({ kind, group, name }) {
  const homes = app.docs[kind].groups.filter((each) => each.name === group && each.type !== "raw");
  for (const home of homes) {
    const index = home.items.findIndex((item) => item.name === name && isPlain(item));
    if (index >= 0) return { group: home, index };
  }
  return null;
}

// What a decision does to a file, before the server hears of it. Returns whether
// to go on.
function changeFile(item, action) {
  const removes = action === "remove" && item.file;
  if (!removes && action !== "fix") return true;
  const file = `${item.static.kind}.yaml`;
  const at = inFile(item.static);
  if (!at) {
    toast(`${item.static.name} couldn't be found in ${file}. Change it there by hand.`, { error: true });
    return !!removes;
  }
  editFile(item.static.kind, () => {
    if (removes) at.group.items.splice(at.index, 1);
    else at.group.items[at.index].config.href = item.now;
  });
  toast(removes ? `Removed ${item.static.name} from ${file}` : `Updated ${item.static.name} in ${file}`, { action: "Undo", run: undo });
  return true;
}

async function decide(item, action) {
  if (!changeFile(item, action)) return;
  try {
    draw(await api(`/api/dynamic/tank/${item.id}`, { body: { action } }));
  } catch (err) {
    toastError(err);
  }
  loadDynamic().catch(toastError);
}

const when = (at) => new Date(at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
const look = (action, first) => (action.danger ? "btn--danger" : first ? "btn--main" : "");

function row(item) {
  const buttons = item.actions.map((action, i) =>
    h("button", { type: "button", class: `btn btn--small ${look(action, !i)}`, onclick: () => decide(item, action.id) }, action.label));
  return h("li", { class: "tank-item", dataset: { kind: item.kind } },
    h("div", { class: "tank-words" }, h("strong", {}, item.title), h("p", {}, item.text),
      h("span", { class: "note" }, [item.outcome, when(item.at)].filter(Boolean).join(", "))),
    buttons.length > 0 && h("div", { class: "tank-actions" }, buttons));
}

// New apps that no section took wait in Unassigned, off the dashboard.
function unsorted() {
  if (!model.unsorted) return null;
  const sort = () => { dialog.close(); open.setup("sort"); };
  return h("div", { class: "tank-item tank-sort", id: "tank-sort" },
    h("div", { class: "tank-words" }, h("strong", {}, `${plural(model.unsorted, "new app")} with no section`),
      h("p", {}, "No section takes them, so they wait in Unassigned and aren't on the dashboard yet.")),
    h("div", { class: "tank-actions" }, h("button", { type: "button", class: "btn btn--small btn--main", onclick: sort }, "Sort them")));
}

function draw({ waiting, done }) {
  body.replaceChildren(
    unsorted() || "",
    h("h3", { class: "quiet-title" }, waiting.length ? "Waiting for you" : "Nothing is waiting"),
    waiting.length ? h("ul", { class: "tank-list", id: "tank-waiting" }, waiting.map(row)) : h("p", { class: "text" }, NOTHING),
    done.length > 0 && h("h3", { class: "quiet-title" }, "Done"),
    done.length > 0 && h("ul", { class: "tank-list", id: "tank-done" }, done.map(row)));
}

open.tank = () => {
  if (!dialog.open) dialog.showModal();
  api("/api/dynamic/tank").then(draw).catch(toastError);
};

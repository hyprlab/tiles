/* What can be done to the marked items: the bar at the foot of the board, and
 * the menu of everywhere they can go, which one item has too. */
import { deleteItems, moveItems } from "./actions.js";
import { $, plural, setText } from "./dom.js";
import { arranged } from "./drafts.js";
import { capital } from "./kinds.js";
import { markedIds, startMarking, stopMarking } from "./marks.js";
import { openMenu } from "./menu.js";
import { app, doc, onChange } from "./store.js";
import { otherKind, transfer } from "./transfer.js";

const bar = $("#marks");

function moveTo(ids, gid) {
  ids.forEach(arranged);
  moveItems(ids, gid);
  stopMarking();
  $(`#board [data-iid="${ids[0]}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
}

// The other file; then the groups here, but the one they are all in, and those there.
function places(ids) {
  const d = doc();
  const to = app.docs[otherKind()];
  const from = new Set(ids.map((id) => d.find(id).group.id));
  const here = d.homes().filter((group) => from.size > 1 || !from.has(group.id));
  const named = (group, { cfg }) => group.name || `New ${cfg.group}`;
  return [
    { label: capital(to.kind), icon: to.kind, detail: `The ${to.cfg.group} of the same name, made if needed`, run: () => transfer(ids, to.kind) },
    null,
    ...here.map((group) => ({ label: named(group, d), run: () => moveTo(ids, group.id) })),
    ...to.homes().map((group) => ({ label: named(group, to), detail: capital(to.kind), run: () => transfer(ids, to.kind, group.id) })),
  ];
}

export function openPlaces(at, ids) {
  if (ids.length) openMenu(at, places(ids), { align: "start", find: `Move to a ${doc().cfg.group}` });
}

// On one of the marked, for all of them.
export function marksMenu(at) {
  const ids = markedIds();
  openMenu(at, [
    { label: `Move ${plural(ids.length, doc().cfg.item)}…`, icon: "move", run: () => openPlaces(at, ids) },
    { label: "Clear the selection", icon: "close", run: stopMarking },
    null,
    { label: `Delete ${plural(ids.length, doc().cfg.item)}`, icon: "delete", danger: true, run: () => deleteItems(ids) },
  ]);
}

function draw() {
  const n = app.marked.size;
  document.documentElement.classList.toggle("is-marking", app.marking);
  bar.hidden = !app.marking;
  $("#select-many").setAttribute("aria-pressed", String(app.marking));
  setText($("#marks-count"), n ? `${n.toLocaleString()} selected` : `Click ${doc().cfg.items} to select them`);
  $("#marks-move").disabled = $("#marks-delete").disabled = !n;
}

export const toggleMarking = () => (app.marking ? stopMarking : startMarking)();
$("#select-many").addEventListener("click", toggleMarking);
$("#marks-move").addEventListener("click", (e) => openPlaces(e.currentTarget, markedIds()));
$("#marks-delete").addEventListener("click", () => deleteItems(markedIds()));
$("#marks-close").addEventListener("click", stopMarking);
onChange((why) => { if (why !== "here") draw(); });

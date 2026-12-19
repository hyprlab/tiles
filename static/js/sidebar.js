/* The sidebar: the two files, and the groups of the one in front. Groups are
 * put in order here, or dropped on the other file, and items can be dropped on them. */
import { matches, startGroup } from "./board.js";
import { inOrder } from "./dashboard.js";
import { onDash, sideShown } from "./dash-sides.js";
import { $, $$, h, setChildren, setText } from "./dom.js";
import { dropSection, lift, onAim, sortable } from "./drag.js";
import { groupMenu } from "./group-menu.js";
import { capital } from "./kinds.js";
import { openMenu } from "./menu.js";
import { app, changed, doc, onChange, selected, show } from "./store.js";
import { setSidebar } from "./views.js";

const list = $("#sections");
const rows = new Map();
let aimed = null;   // the group last gone to, or last worked in

let lent = null;    // the other file, while something from this one is held over it

// Beside the dashboard: the sections on it, to jump to and not to change.
const shownDoc = () => (app.dashboard ? app.docs[sideShown()] : app.docs[lent] || doc());
const sectionsShown = () => $$(app.dashboard ? "#dashboard .dash-group:not([hidden])" : "#board .group:not([hidden])");
const sectionOf = (id) => sectionsShown().find((el) => el.dataset.gid === id);

// The section may be on the screen already, among others: point it out.
function goTo(id) {
  setSidebar(false);
  const section = sectionOf(id);
  if (!section) return;
  section.scrollIntoView({ behavior: "smooth", block: "start" });
  ($(".group-name, .dash-name", section) || section).animate([{ background: "var(--pressed)", offset: 0.5 }], { duration: 1100, easing: "ease-out" });
  aimed = id;
  findHere();
}

function makeRow(id) {
  const row = h("button", {
    class: "navitem", type: "button", dataset: { gid: id },
    onclick: () => goTo(id),
    oncontextmenu: (e) => { e.preventDefault(); if (!app.dashboard) openMenu({ x: e.clientX, y: e.clientY }, groupMenu(id)); },
  }, h("span", { class: "navitem-name" }), h("span", { class: "fresh", title: "Not saved yet" }), h("span", { class: "navitem-count" }));
  rows.set(id, row);
  return row;
}

function drawRow(group, marks) {
  const row = rows.get(group.id) || makeRow(group.id);
  const found = app.filter ? group.items.filter(matches).length : group.items.length;
  setText($(".navitem-name", row), group.name || `New ${shownDoc().cfg.group}`);
  setText($(".navitem-count", row), group.type === "raw" ? "" : String(found));
  $(".fresh", row).hidden = !(marks.groups.has(group.id) || group.items.some((item) => marks.items.has(item.id)));
  row.classList.toggle("is-empty-result", !!app.filter && !found);
  row.toggleAttribute("data-takes", group.type !== "raw");
  return row;
}

function drawFiles() {
  $$(".nav-primary .navitem").forEach((row) => {
    const { kind } = row.dataset;
    const d = app.docs[kind];
    const on = kind === (app.dashboard ? "dashboard" : app.kind);
    row.classList.toggle("is-active", on);
    if (on) row.setAttribute("aria-current", "page"); else row.removeAttribute("aria-current");
    setText($(".navitem-count", row), d && d.loaded ? String(d.total()) : "");
    $(".fresh", row).hidden = !(d && d.changes().count);
  });
}

function draw() {
  const d = shownDoc();
  const marks = d.changes();
  const groups = app.dashboard ? inOrder(d.groups.filter(onDash)) : d.groups;
  drawFiles();
  order.option("disabled", app.dashboard);
  setText($("#sections-title"), capital(d.cfg.groups));
  const add = $("#add-section");
  add.hidden = app.dashboard;
  add.title = `Add a ${d.cfg.group}`;
  add.setAttribute("aria-label", add.title);
  setChildren(list, groups.map((group) => drawRow(group, marks)));
  for (const id of rows.keys()) if (!groups.some((group) => group.id === id)) rows.delete(id);
}

// Mark the group being looked at as the page scrolls. Several stand side by
// side: that is the one last used while it is in view, or the row's first.
function findHere() {
  const line = 140;
  const shown = sectionsShown().map((el) => ({ el, box: el.getBoundingClientRect() }));
  const inView = ({ el, box }) => el.dataset.gid === aimed && box.bottom > line && box.top < window.innerHeight - line;
  const passed = shown.filter(({ box }) => box.top <= line).at(-1);
  const first = passed && shown.find(({ box }) => Math.abs(box.top - passed.box.top) < 2);
  const { el: here } = shown.find(inView) || first || shown[0] || {};
  const id = here ? here.dataset.gid : null;
  if (id === app.here) return;
  app.here = id;
  changed("here");
}

function markHere() {
  for (const [id, row] of rows) {
    const on = id === app.here;
    if (on && !row.classList.contains("is-active")) row.scrollIntoView({ block: "nearest" });
    row.classList.toggle("is-active", on);
  }
}

$$(".nav-primary .navitem").forEach((row) => row.addEventListener("click", (e) => {
  if (e.ctrlKey || e.metaKey || e.shiftKey) return;   // a new tab, as any link
  e.preventDefault();
  setSidebar(false);
  show(row.dataset.kind);
}));
$("#add-section").addEventListener("click", () => { setSidebar(false); startGroup(); });
$("#menu-open").addEventListener("click", () => setSidebar(true));
$("#sidebar-close").addEventListener("click", () => setSidebar(false));
$("#scrim").addEventListener("click", () => setSidebar(false));

const order = sortable(list, {
  fallbackOnBody: false, fallbackClass: "sortable-fallback",
  // Its rows stay: the one in hand is among them.
  onStart: () => lift("section", false),
  onEnd: ({ item, newIndex }) => dropSection(item.dataset.gid, newIndex),
});

onAim((kind) => {
  if (kind === lent) return;
  lent = kind;
  draw();
});

$("#main").addEventListener("scroll", () => requestAnimationFrame(findHere), { passive: true });
onChange((why) => {
  if (why !== "here") draw();
  const at = selected();
  if (at) aimed = at.group.id;
  findHere();
  markHere();
});

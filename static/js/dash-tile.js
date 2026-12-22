/* One link on the dashboard, its two ways in when it has them (dash-ways.js), and the
 * pencil that edits it. Elements are kept and
 * updated, not rebuilt, so an icon doesn't blink at every letter typed beside it. */
import { config } from "./dashboard-config.js";
import { drawWays, makeWays } from "./dash-ways.js";
import { $, h, setAttributes, setText, svg } from "./dom.js";
import { paint } from "./icon-render.js";
import { hostOf, isPlain, KINDS } from "./kinds.js";
import { app, editItem } from "./store.js";

// Homepage's names for the parts, so a custom.css written for it finds them.
export const NAMES = {
  services: { group: "services-group", head: "service-group-name", item: "service service-card", icon: "service-icon", name: "service-name", text: "service-description" },
  bookmarks: { group: "bookmark-group", head: "bookmark-group-name", item: "bookmark", icon: "bookmark-icon", name: "bookmark-name", text: "bookmark-description" },
};

// Some browsers say there is no hovering on a computer with a mouse, so what the
// pointer does counts and not what they say. A finger has no use for the pencil: it
// would be in the way of the link.
const root = document.documentElement;
["pointerover", "pointermove", "pointerdown"].forEach((type) =>
  document.addEventListener(type, (e) => root.classList.toggle("has-pointer", e.pointerType !== "touch"), { passive: true, capture: true }));

const cells = new Map();   // an item's id, or where it is in a group inside a group -> element

function makeCell(key, item, kind) {
  const names = NAMES[kind];
  const link = h("a", { class: `dash-tile ${names.item}`, rel: "noopener" },
    h("span", { class: `plate ${names.icon}` }),
    h("span", { class: "dash-words" }, h("span", { class: `dash-label ${names.name}` }), h("span", { class: `dash-sub ${names.text}` }),
      h("span", { class: "dash-state service-tags" })),
    h("span", { class: "fresh", title: "Not saved yet", hidden: true }));
  // What is in a group inside a group can only be edited in the file.
  const pencil = item.id && h("button", { type: "button", class: "dash-edit", tabindex: -1, onclick: () => editItem(kind, item.id) }, svg("edit"));
  if (item.id) link.dataset.iid = item.id;
  const cell = h("div", { class: "dash-cell" }, link, makeWays(), pencil);
  cells.set(key, cell);
  return cell;
}

function drawArt(plate, icon, letter) {
  const art = JSON.stringify([icon, letter]);
  if (plate.dataset.drawn === art) return;
  plate.dataset.drawn = art;
  paint(plate, icon, letter);
}

// A service may be given an id, for custom.css, if nothing here has it already.
const idFor = (el, id) => (id && [null, el].includes(document.getElementById(id)) ? String(id) : null);

const safe = (href) => (href && !/^\s*javascript:/i.test(href) ? String(href) : null);

function drawLink(link, name, c) {
  const href = safe(c.href);
  setAttributes(link, { href, target: href && String(c.target || config.target), id: idFor(link, c.id) });
  setText($(".dash-label", link), name);
  setText($(".dash-sub", link), String(c.description || hostOf(c.href) || ""));
  drawArt($(".plate", link), c.icon, String(c.abbr || name.slice(0, 1)));
}

export function drawCell(key, item, kind, fresh) {
  const cell = cells.get(key) || makeCell(key, item, kind);
  const [link, , pencil] = cell.children;
  const name = item.name || `New ${KINDS[kind].item}`;
  const c = isPlain(item) ? item.config : {};
  drawLink(link, name, c);
  // A bookmark that was a service may still have a site monitor; nothing asks it.
  drawWays(cell, name, kind === "services" ? c : {});
  $(".fresh", link).hidden = !fresh;
  if (pencil) setAttributes(pencil, { "aria-label": `Edit ${name}`, title: "Edit (E)" });
  return cell;
}

export function markSelected() {
  for (const { firstChild: link } of cells.values()) link.classList.toggle("is-selected", !!app.selected && link.dataset.iid === app.selected);
}

// All but those that were just drawn.
export function forgetCells(kept) {
  for (const [key, cell] of cells) if (!kept.has(cell)) cells.delete(key);
}

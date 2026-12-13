/* A section in the sorter: a card with its apps, which takes those dropped on it,
 * and, folded under its header, the types or machines it takes by itself. The
 * header is what it is dragged by; a click on it opens or closes the fold. */
import { $, $$, h, setChildren, setText, svg } from "./dom.js";
import { sortable } from "./drag.js";
import { chip } from "./setup-chips.js";

const cards = new Map();    // section id -> element
const opened = new Set();   // those showing what they take

// As wide as the name in it, so the rest of the header can be clicked; where the
// browser can't size a field to its text, near enough.
function fit(name) {
  name.size = Math.max(4, name.value.length + 1);
}

// on: { rename(id, name), remove(id), take(id, value, ticked), drop(key, target, from) }
function make(id, on) {
  const toggle = () => { if (!opened.delete(id)) opened.add(id); on.redraw(); };
  const clicked = (e) => { if (!e.target.closest("input, button")) toggle(); };
  const rename = (e) => { fit(e.target); on.rename(id, e.target.value); };
  const chips = h("div", { class: "chips chips--section", dataset: { target: id } });
  const el = h("div", { class: "setup-section", dataset: { id } },
    h("div", { class: "setup-section-top", onclick: clicked },
      h("span", { class: "setup-grip", "aria-hidden": "true", title: "Drag to move" }, svg("grip")),
      h("input", { class: "input", "aria-label": "Section name", maxlength: 80, oninput: rename }),
      h("span", { class: "note setup-count" }),
      h("button", { type: "button", class: "iconbtn iconbtn--small iconbtn--danger", "aria-label": "Remove this section", title: "Remove this section", onclick: () => on.remove(id) }, svg("delete")),
      h("button", { type: "button", class: "iconbtn iconbtn--small setup-chevron", onclick: toggle }, svg("chevron"))),
    chips,
    h("div", { class: "setup-fold" }, h("div", { class: "setup-rules" }, h("div", { class: "setup-rules-in" }))));
  dropsOn(chips, on);
  cards.set(id, el);
  return el;
}

// What it takes by itself, as boxes in columns.
function drawTakes(el, section, choices, on) {
  const box = ([value, label]) => h("label", { class: "check" },
    h("input", { type: "checkbox", checked: section.takes.includes(value), onchange: (e) => on.take(section.id, value, e.target.checked) }),
    h("span", {}, label));
  const drawn = JSON.stringify([section.takes, choices]);
  if (el.dataset.drawn === drawn) return;
  el.dataset.drawn = drawn;
  setChildren(el, [h("fieldset", { class: "setup-rule" }, h("legend", {}, choices.title, h("span", { class: "note" }, choices.hint)), ...choices.list.map(box))]);
}

// apps: those in it now; choices: { title, hint, list: [[value, label]] }.
export function card(section, apps, choices, on) {
  const el = cards.get(section.id) || make(section.id, on);
  const name = $(".setup-section-top .input", el);
  if (document.activeElement !== name) {
    name.value = section.name;
    fit(name);
  }
  setText($(".setup-count", el), String(apps.length));
  $(".setup-count", el).title = `${apps.length} ${apps.length === 1 ? "app" : "apps"}`;
  setChildren($(".chips", el), apps.map(chip));
  const open = opened.has(section.id);
  const chevron = $(".setup-chevron", el);
  chevron.setAttribute("aria-expanded", String(open));
  chevron.setAttribute("aria-label", open ? `Hide what ${section.name} takes` : `Show what ${section.name} takes`);
  if (open) drawTakes($(".setup-rules-in", el), section, choices, on);
  // What it takes stays drawn while it folds away, but can't be reached.
  el.classList.toggle("is-open", open);
  $(".setup-fold", el).inert = !open;
  return el;
}

export function forgetCards(ids) {
  for (const id of cards.keys()) if (!ids.has(id)) cards.delete(id);
}

export const openCard = (id) => opened.add(id);

// ————— Dropping apps —————

// Where an app lands is the whole card, or Unassigned, or Hidden, under the
// pointer, not only the row of apps in it. That one is lit, so it is plain.
let lit = null;
let landing = null;   // the section id, "bin" or "hidden" under the pointer

function track(e) {
  const under = document.elementFromPoint(e.clientX, e.clientY);
  const hidden = under && under.closest("#bin-hidden-box[open]");
  const target = under && (under.closest(".setup-section") || under.closest(".sort-bin"));
  landing = !target ? null : target.dataset.id || (hidden ? "hidden" : "bin");
  if (target === lit) return;
  if (lit) lit.classList.remove("is-target");
  lit = target;
  if (lit) lit.classList.add("is-target");
}

// A list of chips, from which an app is carried to wherever it is let go.
export function dropsOn(list, on) {
  sortable(list, {
    group: "apps", sort: false, draggable: ".app-chip", fallbackOnBody: false,
    ghostClass: "is-landing", animation: 180, easing: "cubic-bezier(.2, .8, .3, 1)",
    onStart: () => document.addEventListener("pointermove", track),
    onEnd: ({ item, from }) => {
      document.removeEventListener("pointermove", track);
      if (lit) lit.classList.remove("is-target");
      const to = landing;
      lit = landing = null;
      // Let go where it already was, or nowhere, it goes back as it was.
      if (to && to !== from.dataset.target) on.drop(item.dataset.key, to, from.dataset.target);
      else on.redraw();
    },
  });
}

export const allCards = () => $$(".setup-section", $("#sort-sections"));

/* A chip in Found services: something found that no entry is, with its icon, its
 * name and how it is doing. Resting on it shows the rest (found-peek.js); clicking
 * it, with either button, opens what can be done with it. Each has one chip, kept from one drawing to
 * the next. */
import { h, setText } from "./dom.js";
import { paint } from "./icon-render.js";

const chips = new Map();   // id -> element

function make(id, data, onclick, onmenu) {
  const el = h("button", {
    type: "button", class: "app-chip", dataset: { ...data, id }, onclick: (e) => onclick(e.currentTarget),
    oncontextmenu: (e) => { e.preventDefault(); onmenu(e.currentTarget, { x: e.clientX, y: e.clientY }); },
  },
    h("span", { class: "plate", "aria-hidden": "true" }), h("span", { class: "app-chip-name" }));
  chips.set(id, el);
  return el;
}

// thing: { id, data: { key }, name, icon, state, hint }.
export function chip(thing, onclick, onmenu) {
  const el = chips.get(thing.id) || make(thing.id, thing.data, onclick, onmenu);
  const [plate, name] = el.children;
  const art = `${thing.icon}|${thing.name}`;
  if (plate.dataset.drawn !== art) {
    plate.dataset.drawn = art;
    paint(plate, thing.icon, thing.name.slice(0, 1));
  }
  setText(name, thing.name || "Untitled");
  el.dataset.up = thing.state && thing.state.up !== null ? String(thing.state.up) : "";
  el.setAttribute("aria-label", `${thing.name}. ${thing.hint}`);
  return el;
}

// The chips of what is no longer there are let go.
export function forgetChips(ids) {
  for (const id of chips.keys()) if (!ids.has(id)) chips.delete(id);
}

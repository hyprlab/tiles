/* A chip in "Your services": an entry of services.yaml, or something found that
 * no entry is, with its icon, its name and how it is doing. Resting on it shows
 * the rest (setup-peek.js); clicking it opens what can be done with it. Each
 * thing has one chip, moved from list to list as it is put somewhere else. */
import { h, setText } from "./dom.js";
import { paint } from "./icon-render.js";

const chips = new Map();   // id -> element

function make(id, data, onclick) {
  const el = h("button", { type: "button", class: "app-chip", dataset: { ...data, id }, onclick: (e) => onclick(e.currentTarget) },
    h("span", { class: "plate", "aria-hidden": "true" }), h("span", { class: "app-chip-name" }));
  chips.set(id, el);
  return el;
}

// thing: { id, data: { iid } or { key }, name, icon, state, linked, fixed, hint }.
export function chip(thing, onclick) {
  const el = chips.get(thing.id) || make(thing.id, thing.data, onclick);
  const [plate, name] = el.children;
  const art = `${thing.icon}|${thing.name}`;
  if (plate.dataset.drawn !== art) {
    plate.dataset.drawn = art;
    paint(plate, thing.icon, thing.name.slice(0, 1));
  }
  setText(name, thing.name || "Untitled");
  el.dataset.up = thing.state && thing.state.up !== null ? String(thing.state.up) : "";
  el.classList.toggle("is-linked", !!thing.linked);
  // A group inside a group stays where the file has it.
  el.classList.toggle("is-fixed", !!thing.fixed);
  el.setAttribute("aria-label", `${thing.name}. ${thing.hint}`);
  return el;
}

// The chips of what is no longer there are let go.
export function forgetChips(ids) {
  for (const id of chips.keys()) if (!ids.has(id)) chips.delete(id);
}

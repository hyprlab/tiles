/* An app as the sorter shows it: a chip with its icon and name, dragged into a
 * section or back to Unassigned, or clicked to say what it is; resting on it
 * shows the rest of what is known (setup-peek.js). Each app has one
 * chip, moved from list to list as it is put somewhere else. */
import { h, setText } from "./dom.js";
import { open } from "./dynamic.js";
import { paint } from "./icon-render.js";
import { data } from "./setup-data.js";

const chips = new Map();   // app key -> element

function make(key) {
  const el = h("button", { type: "button", class: "app-chip", dataset: { key }, onclick: () => open.app(key, data.apps) },
    h("span", { class: "plate", "aria-hidden": "true" }), h("span", { class: "app-chip-name" }));
  chips.set(key, el);
  return el;
}

export function chip(found) {
  const el = chips.get(found.key) || make(found.key);
  const [plate, name] = el.children;
  const art = `${found.icon}|${found.name}`;
  if (plate.dataset.drawn !== art) {
    plate.dataset.drawn = art;
    paint(plate, found.icon, found.abbr || found.name.slice(0, 1));
  }
  setText(name, found.name);
  el.setAttribute("aria-label", `${found.name}. Drag it into a section, or click to change it.`);
  return el;
}

// The chips of apps no longer found are let go.
export function forgetChips() {
  const keys = new Set(data.apps.map((found) => found.key));
  for (const key of chips.keys()) if (!keys.has(key)) chips.delete(key);
}

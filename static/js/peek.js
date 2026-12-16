/* A card with everything known about something, shown beside it while the pointer
 * rests on it or the keyboard is on it, with a triangle to it. Gone the moment it
 * is pressed or anything scrolls. Found services shows one for each chip
 * (found-peek.js), the dashboard one for each link (dash-peek.js). */
import { GAP, point } from "./arrow.js";
import { h, setChildren } from "./dom.js";
import { paint } from "./icon-render.js";

const WAIT = 350;   // ms the pointer rests before it shows
const EDGE = 8;     // px it keeps from the window's edges

// Where the card stands on each side of the thing, and whether it fits there.
const SIDES = {
  left: (at, width) => ({ left: at.left - GAP - width, top: at.top + at.height / 2 - 24, fits: at.left - GAP - width >= EDGE }),
  right: (at, width) => ({ left: at.right + GAP, top: at.top + at.height / 2 - 24, fits: at.right + GAP + width <= innerWidth - EDGE }),
  below: (at, width, height) => ({ left: at.left + (at.width - width) / 2, top: at.bottom + GAP, fits: at.bottom + GAP + height <= innerHeight - EDGE }),
  above: (at, width, height) => ({ left: at.left + (at.width - width) / 2, top: at.top - GAP - height, fits: at.top - GAP - height >= EDGE }),
};

const within = (n, size, room) => Math.max(EDGE, Math.min(n, room - size - EDGE));

// On the first of the sides that has room, or the last; always on screen.
function place(card, el, choose) {
  const at = el.getBoundingClientRect();
  const { width, height } = card.getBoundingClientRect();
  const sides = typeof choose === "function" ? choose() : choose;
  const side = sides.find((each) => SIDES[each](at, width, height).fits) || sides.at(-1);
  const { left, top } = SIDES[side](at, width, height);
  card.style.left = `${within(left, width, innerWidth)}px`;
  card.style.top = `${within(top, height, innerHeight)}px`;
  point(card, at, side);
}

// What a card says: an icon, a name and what it is, then label and value for
// each fact. A fact with "up" is a state, colored by it. Or only text, to explain.
function parts({ icon, name, about, facts, notes = [], text }) {
  if (text) return [h("p", { class: "peek-text" }, text)];
  const plate = h("span", { class: "plate", "aria-hidden": "true" });
  paint(plate, icon, (name || "?").slice(0, 1));
  const rows = facts.filter(({ value }) => value).flatMap(({ label, value, up }) =>
    [h("dt", {}, label), h("dd", { dataset: up === undefined ? null : { up: String(up) } }, value)]);
  return [
    h("div", { class: "peek-head" }, plate, h("div", {}, h("strong", {}, name || "Untitled"), about && h("p", { class: "note" }, about))),
    rows.length ? h("dl", {}, ...rows) : null,
    ...notes.map((note) => h("p", { class: "note peek-note" }, note)),
  ].filter(Boolean);
}

// A card for every match of selector under root, now and later.
// lookup(el): what parts() takes, or nothing to show none. sides: where it may go,
// in turn, or a function that says so when it shows.
export function peeks(root, { id, selector, lookup, sides }) {
  const card = h("div", { class: "peek", popover: "manual", role: "tooltip", id });
  root.append(card);
  let timer = null;
  let holding = false;   // it is pressed, and may be on its way somewhere

  function hide() {
    clearTimeout(timer);
    timer = null;
    if (card.matches(":popover-open")) card.hidePopover();
  }

  function show(el) {
    const said = !holding && el.isConnected && lookup(el);
    if (!said) return;
    setChildren(card, parts(said));
    if (!card.matches(":popover-open")) card.showPopover();
    place(card, el, sides);
  }

  const of = (target) => target instanceof Element && target.closest(selector);
  root.addEventListener("pointerover", (e) => {
    const el = of(e.target);
    if (!el || el === of(e.relatedTarget) || e.pointerType === "touch") return;
    hide();
    timer = setTimeout(() => show(el), WAIT);
  });
  root.addEventListener("pointerout", (e) => { if (of(e.target) && of(e.target) !== of(e.relatedTarget)) hide(); });
  root.addEventListener("pointerdown", (e) => { if (of(e.target)) { holding = true; hide(); } });
  document.addEventListener("pointerup", () => { holding = false; });
  root.addEventListener("focusin", (e) => {
    const el = of(e.target);
    if (el && el.matches(":focus-visible")) show(el);
  });
  root.addEventListener("focusout", hide);
  document.addEventListener("scroll", hide, true);
  return { hide };
}

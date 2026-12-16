/* A card with everything known about something, shown beside it while the pointer
 * rests on it or the keyboard is on it, with a triangle to it. Gone the moment it
 * is pressed or anything scrolls. Found services shows one for each chip
 * (found-peek.js), the dashboard one for each link (dash-peek.js). */
import { GAP, point } from "./arrow.js";
import { h, setChildren } from "./dom.js";
import { paint } from "./icon-render.js";

const WAIT = 350;   // ms the pointer rests before it shows
const EDGE = 8;     // px it keeps from the window's edges

// Where the card stands on each side of the thing, and whether it fits there. fit:
// what it spans beside the thing ({left, right}), and its top there, when they are
// said. Said, a side with nothing to span has no room.
const beside = (at, fit) => fit.top ?? at.top + at.height / 2 - 24;
const lined = (fit, side, left, width) => (fit.span ? !!fit.span[side] : true) && left >= EDGE && left + width <= innerWidth - EDGE;
const SIDES = {
  left: (at, width, height, fit) => {
    const left = fit.span?.left ? fit.span.left.left : at.left - GAP - width;
    return { left, top: beside(at, fit), fits: lined(fit, "left", left, width) };
  },
  right: (at, width, height, fit) => {
    const left = fit.span?.right ? fit.span.right.left : at.right + GAP;
    return { left, top: beside(at, fit), fits: lined(fit, "right", left, width) };
  },
  below: (at, width, height) => ({ left: at.left + (at.width - width) / 2, top: at.bottom + GAP, fits: at.bottom + GAP + height <= innerHeight - EDGE }),
  above: (at, width, height) => ({ left: at.left + (at.width - width) / 2, top: at.top - GAP - height, fits: at.top - GAP - height >= EDGE }),
};

const within = (n, size, room) => Math.max(EDGE, Math.min(n, room - size - EDGE));

// Its width on that side, its least height, and the custom properties its look takes,
// when said; then where it would stand there.
function trial(card, at, fit, side) {
  const span = fit.span && fit.span[side];
  const width = span ? span.right - span.left : fit.width;
  card.style.width = width ? `${width}px` : "";
  card.style.minHeight = fit.minHeight ? `${fit.minHeight}px` : "";
  for (const [name, value] of Object.entries(fit.vars || {})) card.style.setProperty(name, value);
  const box = card.getBoundingClientRect();
  return { ...SIDES[side](at, box.width, box.height, fit), width: box.width, height: box.height };
}

// On the first of the sides that has room, or the last; always on screen.
// fitting(el, box): how it fits in with what it is beside (trial(), SIDES), if at all.
function place(card, el, choose, fitting) {
  const at = el.getBoundingClientRect();
  const fit = (fitting && fitting(el, at)) || {};
  const sides = typeof choose === "function" ? choose() : choose;
  const side = sides.find((each) => trial(card, at, fit, each).fits) || sides.at(-1);
  const { left, top, width, height } = trial(card, at, fit, side);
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
// in turn, or a function that says so when it shows. fit: as place() takes it.
export function peeks(root, { id, selector, lookup, sides, fit }) {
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
    place(card, el, sides, fit);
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

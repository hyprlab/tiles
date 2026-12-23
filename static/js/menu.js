/* A menu at a button, or where the pointer is. */
import { GAP, point, snap } from "./arrow.js";
import { $$, h, svg } from "./dom.js";
import { slideTo } from "./menu-slide.js";
import { toastError } from "./toast.js";

// Its corners are round for 14px, and the triangle is 17px across: it stands this far
// from them, or at least clear of the curve where the window leaves no room for that.
const CLEAR = 27;
const LEAST = 23;
// How far a menu reaches past something of this size, for the triangle to be at its middle.
const past = (size) => Math.max(0, CLEAR - size / 2);

let open = null;

export function closeMenu() {
  if (!open) return;
  const { el, anchor } = open;
  open = null;
  if (el.contains(document.activeElement) && anchor) anchor.focus();
  el.remove();
  if (anchor) anchor.setAttribute("aria-expanded", "false");
}

// What an entry says: its label, and under it, small, what tells it from another,
// a line each when there are several.
const lines = (detail) => [detail].flat().filter(Boolean).map((line) => h("span", { class: "menu-detail" }, line));
const words = ({ label, detail }) => (detail
  ? h("span", { class: "menu-words" }, h("span", {}, label), lines(detail))
  : label);

// entries: [{ label, detail, icon, run, danger, disabled, ticked }], null for a rule
// between. ticked: with a green check at its end, whose meaning its detail says.
// With sub instead of run, a submenu: sub() gives its { entries, find }, or null to
// show none after all. With check beside run, check() may have something to ask first:
// it resolves to a page for that, { title, note, entries }, or null to go on and run.
const row = (entry) => h("button", {
  type: "button", role: "menuitem", class: entry.danger && "is-danger", disabled: entry.disabled,
  "aria-haspopup": entry.sub ? "menu" : null,
  onclick: (e) => choose(entry, e.currentTarget),
}, entry.icon && svg(entry.icon), words(entry), entry.ticked && svg("check", "menu-tick"), entry.sub && svg("chevron-right", "menu-into"));

// The list scrolls inside the menu, so the triangle on its edge isn't cut off.
// title: a submenu's, on the button that goes back. heading: that of a menu that asks
// something at once. note: what it says over its list.
function makePage({ entries, find, title, heading, note }) {
  const list = h("div", { class: "menu-list" }, entries.map((entry) => (entry === null ? h("hr") : row(entry))));
  return h("div", { class: "menu-page" },
    title && h("button", { type: "button", class: "menu-back", "aria-label": `Back from ${title}`, onclick: goBack }, svg("back"), title),
    heading && h("div", { class: "menu-heading" }, heading),
    find && h("div", { class: "menu-finder" }, finder(list, find)),
    note && h("div", { class: "menu-note", id: "menu-note" }, note), list);
}

const shown = (el) => $$("button:enabled", el).filter((button) => !button.hidden);

// A field over a long list, which scrolls under it, keeps only what has every
// word typed in it, and Enter picks the first of those.
function finder(list, placeholder) {
  const input = h("input", { class: "input menu-find", type: "search", placeholder, "aria-label": placeholder, autocomplete: "off" });
  input.addEventListener("input", () => {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    $$("button", list).forEach((button) => { button.hidden = !words.every((word) => button.textContent.toLowerCase().includes(word)); });
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && shown(list)[0]) { e.preventDefault(); shown(list)[0].click(); }
  });
  return input;
}

// Under what it belongs to, or over it when there is no room below, and always
// on screen, with a triangle to it. Its right edge is the anchor's, or with align
// "start" its left, or a little past it when that is small or a point. beside: to the
// left of that instead, where there is room.
function place(el, at, align, beside) {
  if (beside && placeLeft(el, beside)) return;
  const box = at instanceof Element ? at.getBoundingClientRect() : { left: at.x, right: at.x, top: at.y, bottom: at.y, width: 0, height: 0 };
  const wanted = align === "start" || !(at instanceof Element) ? box.left - past(box.width) : box.right - el.offsetWidth + past(box.width);
  const below = box.bottom + GAP + el.offsetHeight < innerHeight;
  el.style.left = `${snap(Math.max(8, Math.min(wanted, innerWidth - el.offsetWidth - 8)))}px`;
  el.style.top = `${snap(below ? box.bottom + GAP : Math.max(8, box.top - el.offsetHeight - GAP))}px`;
  point(el, box, below ? "below" : "above", LEAST);
}

// To the left of what it is about, its top level with it or a little over, with the
// triangle to it; false when there is no room there.
function placeLeft(el, beside) {
  const box = beside instanceof Element ? beside.getBoundingClientRect() : beside;
  el.classList.add("menu--beside");
  const left = box.left - GAP - el.offsetWidth;
  if (left < 8) {
    el.classList.remove("menu--beside");
    return false;
  }
  el.style.left = `${snap(left)}px`;
  el.style.top = `${snap(Math.max(8, Math.min(box.top - past(box.height), innerHeight - el.offsetHeight - 8)))}px`;
  point(el, box, "left", LEAST);
  return true;
}

const focusFirst = (page) => {
  const first = page.querySelector(".menu-find") || page.querySelector(".menu-list button:enabled");
  if (!first) return;
  if (page.querySelector(".menu-note")) first.setAttribute("aria-describedby", "menu-note");
  first.focus({ preventScroll: true });
};

function choose(entry, from) {
  if (entry.check) checkFirst(entry, from);
  else if (entry.sub) goInto(entry.sub(), from, entry.label);
  else {
    closeMenu();
    entry.run();
  }
}

// Closed, or gone back from, while it was being checked: it wasn't chosen after all.
async function checkFirst(entry, from) {
  const { el, page } = open;
  if (page.inert) return;
  page.inert = true;
  const still = () => open && open.el === el && open.page === page;
  try {
    const asks = await entry.check();
    if (!still()) return;
    if (asks) goInto(asks, from, asks.title);
    else {
      closeMenu();
      entry.run();
    }
  } catch (err) {
    if (still()) closeMenu();
    toastError(err);
  } finally {
    page.inert = false;
  }
}

// into: the entry of the page before that led to a submenu.
function goInto(found, into, title) {
  if (!found) {
    closeMenu();
    return;
  }
  const page = makePage({ title, ...found });
  open.before.push({ page: open.page, into });
  open.page = page;
  slideTo(open.el, page, open.place, true);
  focusFirst(page);
}

function goBack() {
  const { page, into } = open.before.pop();
  open.page = page;
  slideTo(open.el, page, open.place, false);
  into.focus({ preventScroll: true });
}

// at: the button it belongs to, or { x, y }. find: a placeholder, for a field
// that narrows the list. beside: what it is about, an element or its box, for it
// to open to the left of that rather than under the button, where there is room.
// heading, note: as a page has them (makePage).
export function openMenu(at, entries, { align = "end", find = "", beside = null, heading = "", note = null } = {}) {
  const again = open && open.anchor === at;
  closeMenu();
  if (again) return;
  const page = makePage({ entries, find, heading, note });
  const el = h("div", { class: "menu", role: "menu" }, h("div", { class: "menu-view" }, page));
  const anchor = at instanceof Element ? at : null;
  // Inside a window that is open, or it would be drawn under it.
  ((anchor && anchor.closest("dialog[open]")) || document.body).append(el);
  const stand = () => place(el, at, align, beside);
  stand();
  if (anchor) anchor.setAttribute("aria-expanded", "true");
  open = { el, anchor, page, place: stand, before: [] };
  focusFirst(page);
}

// Into a submenu with the right arrow and out of it with the left, but not from a
// field, where they go through what is typed.
function sideways(e) {
  const at = document.activeElement;
  if (at.matches("input")) return false;
  if (e.key === "ArrowRight" && open.page.contains(at) && at.getAttribute("aria-haspopup")) at.click();
  else if (e.key === "ArrowLeft" && open.before.length) goBack();
  else return false;
  return true;
}

function onKey(e) {
  if (!open) return;
  if (e.key === "Escape" || e.key === "Tab") {
    e.preventDefault();
    e.stopPropagation();
    closeMenu();
    return;
  }
  const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (!step && !sideways(e)) return;
  e.preventDefault();
  e.stopPropagation();
  if (!step) return;
  const choices = shown(open.page);
  if (choices.length) choices[(choices.indexOf(document.activeElement) + step + choices.length) % choices.length].focus();
}

document.addEventListener("keydown", onKey, true);
document.addEventListener("pointerdown", (e) => {
  if (open && !open.el.contains(e.target) && !(open.anchor && open.anchor.contains(e.target))) closeMenu();
});
// The page moving leaves it behind; its own list scrolling does not.
window.addEventListener("scroll", (e) => { if (open && !open.el.contains(e.target)) closeMenu(); }, { passive: true, capture: true });

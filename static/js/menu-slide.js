/* From a menu to a submenu of it and back, in the same popout, as GNOME has it: one
 * page slides out to the side as the other slides in, and the popout grows or shrinks
 * to fit the new one, its triangle staying on what it belongs to. */
import { $ } from "./dom.js";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const SLIDE = { duration: 260, easing: "cubic-bezier(.2, .8, .3, 1)" };
let stop = () => {};   // puts the last one at its end

const measure = (el) => {
  const { width, height } = getComputedStyle(el);
  return { width, height, top: el.style.top, left: el.style.left, "--arrow-at": el.style.getPropertyValue("--arrow-at") };
};

// page: what the menu shows from now on. place(): stands the menu where it goes at its
// new size. forward: into a submenu; else back out of one.
export function slideTo(el, page, place, forward) {
  stop();
  const view = $(".menu-view", el);
  const was = view.firstElementChild;
  const before = measure(el);
  const wide = `${view.clientWidth}px`;
  was.replaceWith(page);
  place();
  if (still.matches) return;
  const after = measure(el);
  page.style.width = `${view.clientWidth}px`;
  was.style.width = wide;
  was.classList.add("is-leaving");
  was.inert = true;
  view.append(was);
  const aside = (on) => (on ? ["100%", "0"] : ["0", "-100%"]);
  const [comes, goes] = forward ? [aside(true), aside(false)] : [aside(false).reverse(), aside(true).reverse()];
  const moves = [
    el.animate(Object.fromEntries(Object.keys(after).map((key) => [key, [before[key], after[key]]])), SLIDE),
    page.animate({ translate: comes }, SLIDE),
    was.animate({ translate: goes }, SLIDE),
  ];
  stop = () => {
    stop = () => {};
    moves.forEach((move) => move.cancel());
    was.remove();
    was.classList.remove("is-leaving");
    was.inert = false;
    was.style.width = page.style.width = "";
  };
  const end = stop;
  moves[0].onfinish = () => { if (stop === end) stop(); };
}

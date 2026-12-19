/* Services and bookmarks trading places on the dashboard. What was there fades, and
 * what comes rises a little into its place, as a wave from the top left to the bottom
 * right. Each one's turn is where it is on the screen, so the wave takes as long with
 * ten as with a hundred, and what is below the screen is simply there. */
import { $, $$ } from "./dom.js";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
// Half a second in all (the maintainer, 2026-12-19): the fade, the last one's turn, its rise.
const RISE = { duration: 250, easing: "cubic-bezier(.22, .61, .36, 1)", fill: "backwards" };
const ACROSS = 50;    // ms from the left edge to the right
const DOWN = 140;     // and from the top to the foot of the screen
const FADE = { duration: 60, easing: "ease-out", fill: "forwards" };
const grid = $("#dash-groups");

const root = document.documentElement;

let leaving = null;
let rising = [];

// Glass gets its blur back once nothing moves, and gently.
function settle() {
  root.classList.remove("is-rising");
  rising.map((move) => move.effect.target).filter((el) => getComputedStyle(el).backdropFilter !== "none")
    .forEach((el) => el.animate({ backdropFilter: ["blur(0px)"] }, { duration: 240, easing: "ease-out" }));
}

function rise() {
  root.classList.add("is-rising");
  const { left, top, width } = grid.getBoundingClientRect();
  const height = Math.max(1, window.innerHeight - top);
  // A section with a surface of its own comes with what is on it; moved too, its
  // contents would rise twice.
  const surfaces = $$("#dashboard.has-groups .dash-group").map((el) => [el, { opacity: [0, 1] }]);
  const parts = $$(".dash-name, .dash-nested h3, .dash-tile", grid).map((el) => [el, { opacity: [0, 1], translate: ["0 14px", "0 0"] }]);
  const placed = [...surfaces, ...parts].map(([el, frames]) => ({ el, frames, box: el.getBoundingClientRect() }));
  rising = placed.filter(({ box }) => box.width && box.top < window.innerHeight && box.bottom > 0).map(({ el, frames, box }) => {
    const delay = ((box.left - left) / width) * ACROSS + (Math.max(0, box.top - top) / height) * DOWN;
    return el.animate(frames, { ...RISE, delay });
  });
  const wave = rising;
  Promise.allSettled(wave.map((move) => move.finished)).then(() => { if (wave === rising) settle(); });
}

// Make the change between the two. Asked again before it was made, only the last
// one is.
export function cascade(change) {
  if (leaving) leaving.cancel();
  if (still.matches) {
    change();
    return;
  }
  const fade = grid.animate({ opacity: 0 }, FADE);
  leaving = fade;
  fade.onfinish = () => {
    leaving = null;
    rising.forEach((move) => move.cancel());
    change();
    rise();
    fade.cancel();
  };
}

/* The left edge of a panel on the right, dragged to make the panel wider: never
 * so narrow a form doesn't fit, nor so wide the page beside it has no room. Kept
 * in this browser: one width for all the panels, and one for the YAML, which
 * wants more. Arrow keys move it too, and a double click puts it back. */
import { $, $$, keep, recall } from "./dom.js";

const STEP = 24;          // px an arrow key moves it
const PAGE_LEFT = 360;    // px the page keeps beside it

const narrowest = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--inspector-base")) || 372;
const widest = () => Math.max(narrowest(), innerWidth - $("#main").getBoundingClientRect().left - PAGE_LEFT);

function drags(grip, panel, set) {
  const now = () => panel.getBoundingClientRect().width;
  grip.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    grip.setPointerCapture(e.pointerId);
    const right = panel.getBoundingClientRect().right;
    const move = (ev) => set(right - ev.clientX);
    const done = () => {
      grip.removeEventListener("pointermove", move);
      document.documentElement.classList.remove("is-widening");
      set(now(), true);
    };
    document.documentElement.classList.add("is-widening");
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", done, { once: true });
    grip.addEventListener("pointercancel", done, { once: true });
  });
  grip.addEventListener("keydown", (e) => {
    const step = { ArrowLeft: STEP, ArrowRight: -STEP }[e.key];
    if (!step) return;
    e.preventDefault();
    set(now() + step, true);
  });
  grip.addEventListener("dblclick", () => set(narrowest(), true));
}

// The panels as wide as each other: root has their width, as `property`; key is
// where it is kept.
function widens(panels, root, property, key) {
  const grips = panels.map((panel) => $(".side-grip", panel));
  const set = (width, save = false) => {
    const fits = Math.round(Math.min(Math.max(width, narrowest()), widest()));
    root.style.setProperty(property, `${fits}px`);
    grips.forEach((grip) => grip.setAttribute("aria-valuenow", String(fits)));
    if (save) keep(key, String(fits));
  };
  // A smaller window still leaves the page its room.
  const fit = () => { if (Number(recall(key))) set(Number(recall(key))); };
  fit();
  addEventListener("resize", fit);
  grips.forEach((grip, i) => drags(grip, panels[i], set));
}

const yaml = $("#yaml-panel");
widens($$(".inspector, .side-panel").filter((panel) => panel !== yaml), document.documentElement, "--inspector-w", "hg-panel-width");
widens([yaml], yaml, "--side-w", "hg-yaml-width");

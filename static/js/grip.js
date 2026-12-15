/* The left edge of a panel on the right, dragged to make the panel wider: as
 * wide as the panel a service is edited in at least, and never so wide the page
 * beside it has no room. Kept in this browser. Arrow keys move it too, and a
 * double click puts it back. */
import { $, keep, recall } from "./dom.js";

const STEP = 24;          // px an arrow key moves it
const PAGE_LEFT = 360;    // px the page keeps beside it

const narrowest = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--inspector-w")) || 372;
const widest = () => Math.max(narrowest(), innerWidth - $("#main").getBoundingClientRect().left - PAGE_LEFT);

// panel: what widens; grip: its edge; key: where its width is kept.
export function widens(panel, grip, key) {
  const set = (width, save = false) => {
    const fits = Math.round(Math.min(Math.max(width, narrowest()), widest()));
    panel.style.setProperty("--side-w", `${fits}px`);
    grip.setAttribute("aria-valuenow", String(fits));
    if (save) keep(key, String(fits));
  };
  const now = () => panel.getBoundingClientRect().width;
  const kept = Number(recall(key));
  if (kept) set(kept);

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
  // A smaller window still leaves the page its room.
  addEventListener("resize", () => { if (Number(recall(key))) set(Number(recall(key))); });
}

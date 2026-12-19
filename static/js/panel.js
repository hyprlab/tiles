/* The panels beside the page, sliding in and out: a service's, the dashboard's
 * looks, and those that open from the bar (.side-panel). */
import { $ } from "./dom.js";
import { glide } from "./glide.js";

const shell = $("#shell");
let slides = 0;

// The page is another width with a panel beside it, and its sections reflow:
// `held` keeps its place, so what was clicked stays where the pointer is.
export function slidePanel(panel, open, held) {
  if (panel.inert === !open) return;
  const slide = ++slides;
  glide(() => {
    panel.inert = !open;
    panel.classList.toggle("is-open", open);
    panel.classList.add("is-sliding");
    shell.classList.toggle("has-panel", !!$(":is(.inspector, .side-panel).is-open"));
    shell.classList.add("is-sliding");
  }, held).then(() => {
    if (slide !== slides) return;
    shell.classList.remove("is-sliding");
    document.querySelectorAll(":is(.inspector, .side-panel).is-sliding").forEach((el) => el.classList.remove("is-sliding"));
  });
}

// Where a list about something in a panel opens (menu.js, beside): out of the panel,
// level with the thing, its triangle's point on the panel's edge, a pixel nearer than
// to a button, which it keeps clear of.
export function besidePanel(panel, el) {
  const { top, height } = el.getBoundingClientRect();
  return { left: panel.getBoundingClientRect().left + 1, top, width: 0, height };
}

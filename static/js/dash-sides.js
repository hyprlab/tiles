/* Services or Bookmarks: which of the two the dashboard shows, chosen in the bar.
 * It is the file in front, so Edit Mode opens the one being looked at. Finding looks
 * through both, so then neither is chosen; with only one of them to show there is
 * nothing to choose. */
import { cascade } from "./cascade.js";
import { $, $$ } from "./dom.js";
import { app, showSide } from "./store.js";
import { setFilter } from "./topbar.js";

const bar = $("#dash-sides");
let going = null;   // the one chosen, while the other fades

// What has a place on the dashboard.
export const onDash = (group) => group.type !== "raw" && group.items.length > 0;
const has = (kind) => app.docs[kind].groups.some(onDash);

export function sideShown() {
  const other = app.kind === "services" ? "bookmarks" : "services";
  return !has(app.kind) && has(other) ? other : app.kind;
}

export const isShown = (kind) => !!app.filter || kind === sideShown();

export function drawSides() {
  bar.hidden = !(has("services") && has("bookmarks"));
  const chosen = going || (!app.filter && sideShown());
  $$("button", bar).forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.side === chosen)));
}

function choose(kind) {
  if (kind === going || (!going && !app.filter && kind === sideShown())) return;
  going = kind;
  drawSides();
  cascade(() => {
    going = null;
    // Left for the editor in the meantime.
    if (!app.dashboard) return;
    if (app.filter) setFilter("");
    showSide(kind);
    drawSides();
    $("#main").scrollTo(0, 0);
  });
}

// Turned to for something on that side, if it has anything.
export function lookAt(kind) {
  if (!bar.hidden) showSide(kind);
}

export function otherSide() {
  if (!bar.hidden) choose((going || sideShown()) === "services" ? "bookmarks" : "services");
}

$$("button", bar).forEach((button) => button.addEventListener("click", () => choose(button.dataset.side)));

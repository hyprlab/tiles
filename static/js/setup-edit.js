/* Editing an entry without leaving the setup: the panel that edits it beside the
 * page is lent to the setup window, over its right side, until the setup closes.
 * What is changed there is an edit like any other in the setup, written at Done. */
import { $ } from "./dom.js";
import { app, editItem, select } from "./store.js";

const dialog = $("#setup-window");
const panel = $("#inspector");
const home = { parent: panel.parentElement, next: panel.nextElementSibling };

export const editing = () => panel.parentElement === dialog && !!app.selected;

export function editHere(item) {
  if (panel.parentElement !== dialog) dialog.append(panel);
  editItem("services", item.id);
}

// The panel closes, and goes back beside the page.
export function stopEditing() {
  if (app.selected) select(null);
  if (panel.parentElement === dialog) home.parent.insertBefore(panel, home.next);
}

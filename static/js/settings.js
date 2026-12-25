/* The settings window, the UI kit's (templates/ui/settings.html): its rail,
 * and one pane at a time. On a phone the rail is a screen of its own, and
 * Escape goes back to it. */
import { drawAccount } from "./account.js";
import { drawBackups } from "./backups.js";
import { drawDashboardSettings } from "./dashboard-settings.js";
import { drawFoundSettings } from "./found-settings.js";
import { $, $$, markTab, railKeys, setText } from "./dom.js";
import { drawHomepage } from "./homepage.js";
import { drawPunchdown } from "./punchdown.js";
import "./updates.js";
import { setSidebar } from "./views.js";

const dialog = $("#settings-modal");
const rail = $(".settings-nav-tabs", dialog);
const narrow = window.matchMedia("(max-width: 700px)");
const DRAW = { account: drawAccount, homepage: drawHomepage, dashboard: drawDashboardSettings, machines: drawFoundSettings, notifications: drawFoundSettings, backups: drawBackups, punchdown: drawPunchdown };
let last = "homepage";

function showPane(id) {
  last = id;
  const tab = $(`#settings-tab-${id}`);
  markTab(rail, tab);
  $$(".settings-pane", dialog).forEach((pane) => pane.classList.toggle("is-active", pane.id === `settings-${id}`));
  setText($("#settings-section-title"), $("span", tab).textContent);
  dialog.classList.add("is-showing-pane");
  if (DRAW[id]) DRAW[id]();
}

export function openSettings(pane) {
  setSidebar(false);
  showPane(pane || last);
  if (!pane && narrow.matches) dialog.classList.remove("is-showing-pane");
  if (!dialog.open) dialog.showModal();
}

function back() {
  dialog.classList.remove("is-showing-pane");
  $(`#settings-tab-${last}`).focus();
}

$$('[role="tab"]', rail).forEach((tab) => tab.addEventListener("click", () => showPane(tab.dataset.section)));
railKeys(rail, (tab) => showPane(tab.dataset.section));
$(".settings-back", dialog).addEventListener("click", back);
$$("[data-settings]").forEach((b) => b.addEventListener("click", () => openSettings()));
$$("[data-settings-pane]").forEach((b) => b.addEventListener("click", () => openSettings(b.dataset.settingsPane)));
dialog.addEventListener("cancel", (e) => {
  if (e.target !== dialog || !narrow.matches || !dialog.classList.contains("is-showing-pane")) return;
  e.preventDefault();
  back();
});

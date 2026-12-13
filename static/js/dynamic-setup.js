/* Setting up the Dynamic Dashboard: the machines to ask, then the sorter, where
 * each view's sections and the apps in them are arranged. Everything is kept as
 * it is changed, so it can be left at any step and come back to. */
import { api } from "./api.js";
import { $, $$, setText } from "./dom.js";
import { open, setModel } from "./dynamic.js";
import { data, loadSetup } from "./setup-data.js";
import "./setup-machines.js";
import { peeks } from "./setup-peek.js";
import { flush, showOnly, showView, view } from "./setup-sort.js";
import { show } from "./store.js";
import { toastError } from "./toast.js";
import { setSidebar } from "./views.js";

const dialog = $("#dynamic-setup");
// The last two are the same sorter: the apps on the machines, then the rest.
const STEPS = ["machines", "sort", "homepage"];
const SORTER = { sort: "found", homepage: "homepage" };
let at = 0;
peeks(dialog);

function showStep(step) {
  at = step;
  const sorting = SORTER[STEPS[step]];
  $$(".setup-step", dialog).forEach((el) => { el.hidden = el.dataset.step !== (sorting ? "sort" : STEPS[step]); });
  // The sorter has the whole screen: Unassigned and the sections side by side.
  dialog.classList.toggle("is-sorting", Boolean(sorting));
  if (sorting) showOnly(sorting);
  $$("#setup-at i").forEach((dot, i) => dot.classList.toggle("is-done", i <= step));
  $("#setup-at").setAttribute("aria-label", `Step ${step + 1} of ${STEPS.length}`);
  $("#setup-back").hidden = step === 0;
  setText($("#setup-next"), step === STEPS.length - 1 ? "Done" : "Next");
  $("#setup-body").scrollTo(0, 0);
}

async function next() {
  if (at < STEPS.length - 1) {
    showStep(at + 1);
    return;
  }
  try {
    await flush();
    setModel(await api("/api/dynamic/ready", { body: { ready: true } }));
    dialog.close();
    show("dynamic");
  } catch (err) {
    toastError(err);
  }
}

// The sorter with something new waiting in Unassigned: on the machines, or not.
function newest() {
  const seen = new Set(data.seen);
  const waiting = data.apps.filter((found) => !found.hidden && !found.held && !seen.has(found.key) && Object.values(found.place).includes("bin"));
  return waiting.length && waiting.every((found) => found.source !== "container") ? "homepage" : "sort";
}

// step: "sort" to go straight to the sorter, where what is new waits.
open.setup = async (step = "machines") => {
  setSidebar(false);
  try {
    await loadSetup();
  } catch (err) {
    toastError(err);
    return;
  }
  if (step === "sort") await showView(view);
  showStep(Math.max(0, STEPS.indexOf(step === "sort" ? newest() : step)));
  if (!dialog.open) dialog.showModal();
};

// Whatever is in Unassigned when the window closes has been seen.
dialog.addEventListener("close", () => {
  flush().then(() => data && data.ready && api("/api/dynamic/seen", { body: {} }).then(setModel)).catch(toastError);
});
$("#setup-next").addEventListener("click", next);
$("#setup-back").addEventListener("click", () => showStep(at - 1));

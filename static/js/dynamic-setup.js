/* Setting up the Dynamic Dashboard, a step at a time: the machines, the sections,
 * and where each app goes. Everything is kept as it is changed, so it can be left
 * at any step and come back to. */
import { api } from "./api.js";
import { $, $$, plural, setText } from "./dom.js";
import { open, setModel } from "./dynamic.js";
import "./setup-apps.js";
import { data, loadSetup, onData, send } from "./setup-data.js";
import "./setup-machines.js";
import "./setup-sections.js";
import { show } from "./store.js";
import { toastError } from "./toast.js";
import { setSidebar } from "./views.js";

const dialog = $("#dynamic-setup");
const STEPS = ["machines", "sections", "manual", "apps"];
let at = 0;

function drawNote() {
  const on = data.apps.filter((found) => !found.hidden && !found.held).length;
  setText($("#setup-note"), `${plural(on, "app")} on the dashboard, ${data.apps.length - on} not shown`);
}

function showStep(step) {
  at = step;
  $$(".setup-step", dialog).forEach((el) => { el.hidden = el.dataset.step !== STEPS[step]; });
  $$("#setup-at i").forEach((dot, i) => dot.classList.toggle("is-done", i <= step));
  $("#setup-at").setAttribute("aria-label", `Step ${step + 1} of ${STEPS.length}`);
  $("#setup-back").hidden = step === 0;
  setText($("#setup-next"), step === STEPS.length - 1 ? "Done" : "Next");
  $("#setup-body").scrollTo(0, 0);
}

async function next() {
  // The first time, somewhere to start from.
  if (at === 0 && !data.ready && data.kept.length < 2) await send("/api/dynamic/sections", { body: { preset: "purpose" } });
  if (at < STEPS.length - 1) {
    showStep(at + 1);
    return;
  }
  try {
    setModel(await api("/api/dynamic/ready", { body: { ready: true } }));
    dialog.close();
    show("dynamic");
  } catch (err) {
    toastError(err);
  }
}

open.setup = async () => {
  setSidebar(false);
  try {
    await loadSetup();
  } catch (err) {
    toastError(err);
    return;
  }
  showStep(0);
  if (!dialog.open) dialog.showModal();
};

onData(drawNote);
$("#setup-next").addEventListener("click", next);
$("#setup-back").addEventListener("click", () => showStep(at - 1));

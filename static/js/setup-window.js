/* Your machines and what is found on them: first the machines to ask and whether
 * each looks around its network, then services.yaml beside what was found that
 * isn't in it yet. Everything is kept as it is changed, so it can be left at any
 * step and come back to. */
import { $, $$, setText } from "./dom.js";
import { model, open } from "./found.js";
import { commit, discard, holdChanges, letChangesGo } from "./setup-commit.js";
import { loadSetup } from "./setup-data.js";
import { editing, stopEditing } from "./setup-edit.js";
import "./setup-machines.js";
import "./setup-offer.js";
import { peeks } from "./setup-peek.js";
import { showServices, things } from "./setup-services.js";
import { select } from "./store.js";
import { toastError } from "./toast.js";
import { setSidebar } from "./views.js";

const dialog = $("#setup-window");
const STEPS = ["machines", "services"];
let at = 0;
peeks(dialog, (chip) => things.get(chip.dataset.id));

function showStep(step) {
  at = step;
  const services = STEPS[step] === "services";
  $$(".setup-step", dialog).forEach((el) => { el.hidden = el.dataset.step !== STEPS[step]; });
  // The groups and what was found have the whole screen, side by side.
  dialog.classList.toggle("is-sorting", services);
  showServices(services);
  $$("#setup-at i").forEach((dot, i) => dot.classList.toggle("is-done", i <= step));
  $("#setup-at").setAttribute("aria-label", `Step ${step + 1} of ${STEPS.length}`);
  $("#setup-back").hidden = step === 0;
  setText($("#setup-next"), step === STEPS.length - 1 ? "Done" : "Next");
  if (!services) {
    stopEditing();
    setText($("#setup-note"), "");
  }
  $("#setup-body").scrollTo(0, 0);
}

// Done writes what was changed, once that is confirmed.
async function next() {
  if (at < STEPS.length - 1) showStep(at + 1);
  else if (await commit()) dialog.close();
}

// step: "services" to go straight to services.yaml and what was found.
open.setup = async (step = "machines") => {
  setSidebar(false);
  try {
    await loadSetup();
  } catch (err) {
    toastError(err);
    return;
  }
  if (!dialog.open) await holdChanges();
  showStep(Math.max(0, STEPS.indexOf(step)));
  if (!dialog.open) dialog.showModal();
};

// Closed any other way, what wasn't written is let go, once that is confirmed.
// Esc with an entry open in the panel closes only the panel.
function closing(e) {
  if (e.target !== dialog) return;
  e.preventDefault();
  if (e.type === "cancel" && editing()) select(null);
  else discard().then((gone) => gone && dialog.close());
}
dialog.addEventListener("cancel", closing);
dialog.addEventListener("closing", closing);
dialog.addEventListener("close", () => {
  stopEditing();
  showServices(false);
  letChangesGo();
});
// From the bar: straight to services.yaml, once there is a machine to have found anything.
$("#setup-open").addEventListener("click", () => open.setup(model.machines.length ? "services" : "machines"));
$("#setup-next").addEventListener("click", next);
$("#setup-back").addEventListener("click", () => showStep(at - 1));

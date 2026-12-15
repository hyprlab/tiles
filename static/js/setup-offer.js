/* The setup's second step: how much of what the machines find on their networks
 * is offered beside the containers. The rest waits under Hidden. Shown only when
 * a machine looks around its network. */
import { $, $$ } from "./dom.js";
import { data, onData, send } from "./setup-data.js";

const radios = $$('input[name="setup-detail"]');

onData(() => {
  $("#sort-offer").hidden = !data.machines.some((machine) => machine.discover);
  radios.forEach((radio) => { radio.checked = radio.value === data.options.detail; });
});
radios.forEach((radio) => radio.addEventListener("change", () => send("/api/dynamic/setup/options", { body: { detail: radio.value } })));

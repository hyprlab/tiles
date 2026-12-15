/* The setup's second step: which of what was found is listed, one kind at a time:
 * the containers, the devices that run the network, or the end points people use.
 * Shown only when a machine looks around its network. */
import { $, $$ } from "./dom.js";
import { data, onData } from "./setup-data.js";

const KINDS = {
  containers: (found) => found.source !== "device",
  infrastructure: (found) => found.source === "device" && found.level === "infrastructure",
  endpoints: (found) => found.source === "device" && found.level === "endpoint",
};
const radios = $$('input[name="setup-show"]');
const listeners = [];
let kind = "containers";

export const onShow = (fn) => listeners.push(fn);
export const inView = (found) => KINDS[kind](found);
// Of the containers, those that only serve the others wait under Hidden.
export const isHidden = (found) => found.source !== "device" && found.background;

onData(() => {
  $("#sort-show").hidden = !data.machines.some((machine) => machine.discover);
  if ($("#sort-show").hidden) kind = "containers";
  radios.forEach((radio) => { radio.checked = radio.value === kind; });
});
radios.forEach((radio) => radio.addEventListener("change", () => {
  kind = radio.value;
  listeners.forEach((fn) => fn());
}));

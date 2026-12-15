/* The setup's second step, above what was found: which kind is listed, one at a
 * time (the containers, the devices that run the network, the end points people
 * use, or all of them), and a way to look again now rather than at the next round. */
import { $ } from "./dom.js";
import { data, onData, send } from "./setup-data.js";

const KINDS = {
  containers: (found) => found.source !== "device",
  infrastructure: (found) => found.source === "device" && found.level === "infrastructure",
  endpoints: (found) => found.source === "device" && found.level === "endpoint",
  all: () => true,
};
const choice = $("#bin-show");
const refresh = $("#bin-refresh");
const listeners = [];
let kind = "containers";

export const onShow = (fn) => listeners.push(fn);
export const inView = (found) => KINDS[kind](found);
// Of the containers, those that only serve the others wait under Hidden.
export const isHidden = (found) => found.source !== "device" && found.background;

// Only with a machine that looks around its network is there more than containers.
onData(() => {
  $("#sort-show").hidden = !data.machines.some((machine) => machine.discover);
  if ($("#sort-show").hidden) kind = "containers";
  choice.value = kind;
});
choice.addEventListener("change", () => {
  kind = choice.value;
  listeners.forEach((fn) => fn());
});

// Every machine is asked, and those that may look around their networks do: that
// can take a minute, and the button turns until it is done.
function turning(on) {
  refresh.disabled = on;
  refresh.setAttribute("aria-busy", String(on));
  refresh.querySelector(".i").classList.toggle("spin", on);
}

refresh.addEventListener("click", async () => {
  turning(true);
  await send("/api/dynamic/refresh", { method: "POST" });
  turning(false);
});

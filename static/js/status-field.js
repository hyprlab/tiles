/* Service status chips in the panel: three checks, each on or off by itself. The state
 * of the container Tiles matched the entry to is shown on the dashboard while its
 * switch is on; a device's is what its Ping falls back on when it gets no answer.
 * Whether you are told about either is Notifications, beside Follow it when it
 * moves (link-field.js). Ping and the site monitor are
 * Homepage's own (ping, siteMonitor): each switch shows its field, filled in for
 * you, Ping with an IP address when one is known and the site monitor with the
 * service's address. Resting on any of them says what it is. */
import { $ } from "./dom.js";
import { entryOf, machineOf, model, tell } from "./found.js";
import { setField } from "./inspector.js";
import { hostOf } from "./kinds.js";
import { peeks } from "./peek.js";
import { selected } from "./store.js";

const IP = /^\d{1,3}(\.\d{1,3}){3}$/;
const rowOf = ({ item, group }) => entryOf(group.name, item.name);

// Its address's own IP address, or that of the device or machine Tiles found it on.
function ipOf(at) {
  const host = hostOf(at.item.config.href);
  if (IP.test(host)) return host;
  const found = (rowOf(at) || {}).found;
  if (!found) return "";
  if (found.ip) return found.ip;
  const machine = model.machines.find((each) => each.id === found.machine);
  return machine && IP.test(machine.address) ? machine.address : "";
}

const CHECKS = {
  ping: { on: $("#ping-on"), field: $("#f-ping"), fill: ipOf },
  siteMonitor: { on: $("#monitor-on"), field: $("#f-siteMonitor"), fill: ({ item }) => String(item.config.href || "") },
};
let open = new Set();   // turned on with nothing to fill in, so shown while still empty
let matched = null;     // the entry as the server has it, when it is something found

const PING_TIP = $("#ping-row").dataset.tip;
const DEVICE_PING_TIP = "Ping the address or hostname. If the device doesn't respond but is still detected on the network, " +
  "a status chip will display instead.";

// A container's own state has a switch of its own. A device's is what its ping
// falls back on (dashboard.js), so Ping says so.
function drawState(at) {
  const row = rowOf(at);
  matched = row && row.found ? row : null;
  const device = !!matched && matched.found.source === "device";
  $("#ping-row").dataset.tip = device ? DEVICE_PING_TIP : PING_TIP;
  $("#state-row").hidden = !matched || device;
  if (!matched || device) return;
  $("#state-name").textContent = "Container state";
  $("#state-row").dataset.tip = `Toggle displaying the run state of the container on ${machineOf(matched.found)}. Updates every minute. Only Tiles shows this, not Homepage.`;
  $("#state-on").checked = matched.show !== false;
}

// at: what the panel shows. fresh: it has just been opened on it.
export function drawStatus(at, fresh) {
  if (fresh) open = new Set();
  drawState(at);
  for (const [key, { on, field }] of Object.entries(CHECKS)) {
    on.checked = !!at.item.config[key] || open.has(key);
    field.hidden = !on.checked;
  }
}

for (const [key, { on, field, fill }] of Object.entries(CHECKS)) {
  on.addEventListener("change", () => {
    if (!on.checked) {
      open.delete(key);
      field.value = "";
      setField(key, "");
      return;
    }
    open.add(key);
    field.value = fill(selected());
    field.hidden = false;
    if (field.value) setField(key, field.value);
    else field.focus();
  });
}
$("#state-on").addEventListener("change", (e) => matched && tell("/api/dynamic/show", { entry: matched.key, show: e.target.checked }));
peeks($("#inspector"), { id: "status-tip", selector: "[data-tip]", lookup: (el) => el.dataset.tip && { text: el.dataset.tip }, sides: ["left", "above", "below"] });

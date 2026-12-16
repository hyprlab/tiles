/* Service status in the panel: whether Homepage pings a service and visits its
 * address (ping, siteMonitor). Each is a switch that shows its field, filled in
 * for you: Ping with an IP address when one is known, Site monitor with the
 * service's address. Either can be changed by hand, a host name in Ping too. */
import { $ } from "./dom.js";
import { entryOf, model } from "./found.js";
import { setField } from "./inspector.js";
import { hostOf } from "./kinds.js";
import { selected } from "./store.js";

const IP = /^\d{1,3}(\.\d{1,3}){3}$/;

// Its address's own IP address, or that of the device or machine Tiles found it on.
function ipOf({ item, group }) {
  const host = hostOf(item.config.href);
  if (IP.test(host)) return host;
  const row = entryOf(group.name, item.name);
  const found = row && row.found;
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

// at: what the panel shows. fresh: it has just been opened on it.
export function drawStatus(at, fresh) {
  if (fresh) open = new Set();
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

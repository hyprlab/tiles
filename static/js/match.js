/* Saying by hand what an entry of services.yaml is, when it wasn't paired with
 * anything found by itself: a container or a device that no entry is yet, picked
 * from a list that narrows as you type; or, from Notifications, the other way
 * round. From then on the entry is kept up to date with it, as one made from it in
 * Found services is. */
import { api } from "./api.js";
import { loadSetup } from "./found-data.js";
import { model, whereIs } from "./found.js";
import { openMenu } from "./menu.js";
import { toast, toastError } from "./toast.js";

// What is worth offering first: what isn't hidden, then by name.
const order = (a, b) => Number(a.background) - Number(b.background) || a.name.localeCompare(b.name);

// What tells two of the same name apart: a device's addresses, a container's own
// name, image and address.
function detail(found) {
  const page = found.href && found.href.replace(/^https?:\/\//, "").replace(/\/$/, "");
  const facts = found.source === "device"
    ? [found.ip, found.mac, page !== found.ip && page]
    : [String(found.container).toLowerCase() !== found.name.toLowerCase() && found.container, found.image, page];
  return facts.filter(Boolean).join(" · ");
}

async function match(row, found) {
  try {
    await api("/api/dynamic/placed", { body: { entry: row.key, key: found.key } });
    await loadSetup();
    toast(`${row.name} is ${found.name}, ${whereIs(found)}`);
  } catch (err) {
    toastError(err);
  }
}

// row: the entry, as the server lists it (found.js, entryOf).
export async function matchMenu(anchor, row) {
  let free;
  try {
    free = (await api("/api/dynamic/setup")).unplaced;
  } catch (err) {
    toastError(err);
    return;
  }
  if (!free.length) {
    toast("Everything found is already an entry.");
    return;
  }
  const entries = [...free].sort(order).map((found) => ({ label: `${found.name}, ${whereIs(found)}`, detail: detail(found), run: () => match(row, found) }));
  openMenu(anchor, entries, { align: "start", find: "Find what it is" });
}

// found: something found that no entry is, as Notifications lists it. The entries
// offered are those that are nothing found yet. after: once it is one of them.
export function entryMenu(anchor, found, after) {
  const free = model.entries.filter((entry) => !entry.found).sort((a, b) => a.name.localeCompare(b.name));
  if (!free.length) {
    toast("Every service is already matched to something found.");
    return;
  }
  const tie = async (entry) => {
    try {
      await api("/api/dynamic/placed", { body: { entry: entry.key, key: found.key } });
      toast(`${entry.name} is ${found.name} now`);
    } catch (err) {
      toastError(err);
    }
    await after();
  };
  const entries = free.map((entry) => ({ label: entry.name, detail: entry.group, run: () => tie(entry) }));
  openMenu(anchor, entries, { align: "start", find: "Find the service" });
}

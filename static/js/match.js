/* Saying by hand what an entry of services.yaml is, when it wasn't paired with
 * anything found by itself: a container or a device that no entry is yet, picked
 * from a list that narrows as you type, for one saved or still being added; or,
 * from Notifications and Found services, the other way round. From then on the entry is kept up to
 * date with it, as one made from it in Found services is; and one whose address is
 * another is asked about first, in the same menu (match-address.js). */
import { api } from "./api.js";
import { loadSetup } from "./found-data.js";
import { model, whereIs } from "./found.js";
import { matching, updateAddress } from "./match-address.js";
import { openMenu } from "./menu.js";
import { itemFor, placedKeys } from "./place.js";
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

async function match(row, id, found, change) {
  try {
    await api("/api/dynamic/placed", { body: { entry: row.key, key: found.key } });
    await loadSetup();
    updateAddress(id, change);
    toast(`${row.name} is ${found.name}, ${whereIs(found)}`);
  } catch (err) {
    toastError(err);
  }
}

// Something found that no entry is, picked from a list: choice(found) says what doing
// so does (match-address.js, matching). What a service not saved yet is already to be
// is left out.
export async function pickFound(anchor, choice) {
  let free;
  try {
    const taken = placedKeys();
    free = (await api("/api/dynamic/setup")).unplaced.filter((found) => !taken.has(found.key));
  } catch (err) {
    toastError(err);
    return;
  }
  if (!free.length) {
    toast("Everything found is already an entry.");
    return;
  }
  const entries = [...free].sort(order).map((found) => ({ label: `${found.name}, ${whereIs(found)}`, detail: detail(found), ...choice(found) }));
  openMenu(anchor, entries, { align: "start", find: "Find what it is" });
}

// row: the entry, as the server lists it (found.js, entryOf); id: its item in the page.
export const matchMenu = (anchor, row, id) => pickFound(anchor, (found) => matching(id, found, (change) => match(row, id, found, change)));

// ————— The other way round: which entry something found is —————

const bare = (url) => String(url).replace(/^\w+:\/\//, "").replace(/\/$/, "");
function urlOf(text) {
  try {
    return new URL(/^\w+:\/\//.test(text) ? text : `http://${text}`);
  } catch {
    return null;
  }
}

// What an entry says of where it is: its address, and what it is checked by.
function factsOfEntry(config) {
  const facts = [
    config.href && bare(config.href),
    config.ping && `ping ${config.ping}`,
    config.container && `container ${config.container}${config.server ? ` on ${config.server}` : ""}`,
    config.siteMonitor && config.siteMonitor !== config.href && `monitor ${bare(config.siteMonitor)}`,
  ];
  return facts.filter(Boolean).join(" · ");
}

// How alike they look: the same container, the same address and port or only the
// same host, one's name in the other's, or part of the container's name in the
// entry's address (wordpress-blog, blog.example.com). Nothing alike is 0.
const lower = (text) => String(text || "").toLowerCase();
const urlsOf = (texts) => texts.filter(Boolean).map(urlOf).filter(Boolean);

// 3 for the same address and port, 1 for only the same host.
function nearness(ours, theirs) {
  const same = (test) => ours.some((a) => theirs.some((b) => test(a, b)));
  if (same((a, b) => a.host === b.host && a.port)) return 3;
  return same((a, b) => a.hostname === b.hostname) ? 1 : 0;
}

function likeness(found, config, name) {
  const container = lower(config.container);
  const sameContainer = container && [found.container, found.name].some((each) => lower(each) === container);
  const theirs = urlsOf([config.href, config.siteMonitor, config.ping]);
  const near = nearness(urlsOf([found.href, found.ip]), theirs);
  const called = lower(found.name);
  const named = lower(name).includes(called) || called.includes(lower(name));
  const parts = lower(found.container).split(/[^a-z0-9]+/).filter((part) => part.length > 3 && part !== called);
  const inAddress = theirs.some((url) => parts.some((part) => url.hostname.includes(part)));
  return (sameContainer ? 4 : 0) + near + (named ? 2 : 0) + (inAddress ? 2 : 0);
}

// What a notification is about, as the server lists it.
async function listed(item) {
  const unplaced = await api("/api/dynamic/setup").then((setup) => setup.unplaced, () => []);
  return unplaced.find((each) => each.key === item.key) || { ...item, href: "", container: "", source: item.device ? "device" : "container" };
}

async function tie(entry, id, found, change, after) {
  try {
    await api("/api/dynamic/placed", { body: { entry: entry.key, key: found.key } });
  } catch (err) {
    toastError(err);
    await after();
    return;
  }
  await after();
  updateAddress(id, change);
  toast(`${entry.name} is ${found.name} now`);
}

// found: something that no entry is, as the server lists it. What a menu of the
// entries that are nothing found yet has (menu.js), those most like it first, each with
// where it is; null, and said, when there are none. after: once it is one of them.
export function entriesFor(found, after) {
  const free = model.entries.filter((entry) => !entry.found);
  if (!free.length) {
    toast("Every service is already matched to something found.");
    return null;
  }
  const rows = free.map((entry) => {
    const { id, config = {} } = itemFor(model.entries, entry) || {};
    return { entry, id, config, alike: likeness(found, config, entry.name) };
  });
  rows.sort((a, b) => b.alike - a.alike || a.entry.name.localeCompare(b.entry.name));
  const choice = ({ entry, id, config }) => ({
    label: entry.name, detail: [entry.group, factsOfEntry(config)],
    ...matching(id, found, (change) => tie(entry, id, found, change, after)),
  });
  const likely = rows.filter((row) => row.alike).map(choice);
  const rest = rows.filter((row) => !row.alike).map(choice);
  const between = likely.length && rest.length ? [null] : [];
  return { entries: [...likely, ...between, ...rest], find: "Find the service" };
}

// The same from a notification. beside: where the list opens (menu.js).
export async function entryMenu(anchor, item, beside, after) {
  const list = entriesFor(await listed(item), after);
  if (list) openMenu(anchor, list.entries, { align: "start", find: list.find, beside });
}

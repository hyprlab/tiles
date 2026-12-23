/* Saying by hand what an entry of services.yaml is, when it wasn't paired with
 * anything found by itself, or with the wrong one: a container or a device picked
 * from a list of all of them that narrows as you type, for one saved or still being added; or,
 * from Notifications and Found services, the other way round. From then on the entry is kept up to
 * date with it, as one made from it in Found services is; and one whose address is
 * another is asked about first, in the same menu (match-address.js). */
import { api } from "./api.js";
import { loadSetup } from "./found-data.js";
import { calledOf, matchedWords, model, whereIs } from "./found.js";
import { matching, updateAddress } from "./match-address.js";
import { openMenu } from "./menu.js";
import { itemFor, placedItems, release } from "./place.js";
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

// What a toast says of it: what it is now, what it was, and what that was taken from.
const moved = (name, found, before, owner) => matchedWords(name, found) + (before ? ` instead of ${calledOf(before)}` : "")
  + (owner ? `. ${owner} is no longer matched to it.` : "");

async function match(row, id, found, change, owner) {
  try {
    await api("/api/dynamic/placed", { body: { entry: row.key, key: found.key } });
    release(found.key);
    await loadSetup();
    updateAddress(id, change);
    toast(moved(row.name, found, row.found, owner && owner.name));
  } catch (err) {
    toastError(err);
  }
}

// Everything found, each with the service it is: { found, owner: { id, name, group } },
// no owner for what is none's yet. One waiting to be saved goes before the file's.
async function everything() {
  const { unplaced, entries } = await api("/api/dynamic/setup");
  const waiting = placedItems();
  const ownerOf = (row, key) => {
    const at = waiting.get(key);
    if (at) return { id: at.item.id, name: at.item.name || "a service being added", group: at.group.name };
    return row && { id: (itemFor(entries, row) || {}).id, name: row.name, group: row.group };
  };
  return [
    ...unplaced.map((found) => ({ found, owner: ownerOf(null, found.key) })),
    ...entries.filter((row) => row.found).map((row) => ({ found: row.found, owner: ownerOf(row, row.found.key) })),
  ];
}

// Everything found, in a list: first what the service with this id is now, then what is
// none's, then what is another's, with a green check and whose it is; picking one of
// those takes it from there. choice(found, owner) says what picking it does (match-address.js,
// matching).
export async function pickFound(anchor, id, choice) {
  let all;
  try {
    all = await everything();
  } catch (err) {
    toastError(err);
    return;
  }
  if (!all.length) {
    toast("Nothing has been found on your machines yet.");
    return;
  }
  const mine = ({ owner }) => !!owner && owner.id === id;
  const line = ({ found, owner }) => ({ label: `${found.name}, ${whereIs(found)}`, detail: [detail(found), owner && `Matched to ${owner.name}, in ${owner.group}`], ticked: !!owner });
  const some = (test, does) => all.filter(test).sort((a, b) => order(a.found, b.found)).map((each) => ({ ...line(each), ...does(each) }));
  const pick = ({ found, owner }) => choice(found, owner);
  openMenu(anchor, ruled(
    some(mine, () => ({ detail: "Matched to this service", run: () => {} })),
    some(({ owner }) => !owner, pick),
    some((each) => each.owner && !mine(each), pick),
  ), { align: "start", find: "Find what it is" });
}

// Lists one after another, with a rule between those that have anything in them.
const ruled = (...lists) => lists.filter((list) => list.length).flatMap((list, n) => (n ? [null, ...list] : list));

// row: the entry, as the server lists it (found.js, entryOf); id: its item in the page.
export const matchMenu = (anchor, row, id) => pickFound(anchor, id,
  (found, owner) => matching(id, found, (change) => match(row, id, found, change, owner), { before: row.found, owner }));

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
  toast(moved(entry.name, found, entry.found));
}

// found: something that no entry is, as the server lists it. What a menu of every
// entry has (menu.js), each with where it is: those that are nothing found, the most
// like it first, then those that are something already, with a green check and what;
// picking one of those makes it this instead. null, and said, when there are none.
// after: once it is one of them.
export function entriesFor(found, after) {
  if (!model.entries.length) {
    toast("There are no services to match it to yet.");
    return null;
  }
  const rows = model.entries.map((entry) => {
    const { id, config = {} } = itemFor(model.entries, entry) || {};
    return { entry, id, config, alike: likeness(found, config, entry.name) };
  });
  rows.sort((a, b) => b.alike - a.alike || a.entry.name.localeCompare(b.entry.name));
  const choice = ({ entry, id, config }) => ({
    label: entry.name, detail: [entry.group, factsOfEntry(config), entry.found && `Matched to ${calledOf(entry.found)}, ${whereIs(entry.found)}`],
    ticked: !!entry.found, ...matching(id, found, (change) => tie(entry, id, found, change, after), { before: entry.found }),
  });
  const some = (test) => rows.filter(test).map(choice);
  const entries = ruled(some((row) => !row.entry.found && row.alike), some((row) => !row.entry.found && !row.alike), some((row) => row.entry.found));
  return { entries, find: "Find the service" };
}

// The same from a notification. beside: where the list opens (menu.js).
export async function entryMenu(anchor, item, beside, after) {
  const list = entriesFor(await listed(item), after);
  if (list) openMenu(anchor, list.entries, { align: "start", find: list.find, beside });
}

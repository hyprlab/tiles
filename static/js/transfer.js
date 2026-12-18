/* A service made a bookmark, or a bookmark a service: the same entry in the other
 * file, with every setting it had, so it can go back as it was. What the other
 * kind can't be stays where it is, and the message says why. */
import { follow, take } from "./crossing.js";
import { newId } from "./doc.js";
import { plural } from "./dom.js";
import { commitDraft } from "./drafts.js";
import { capital, isPlain, KINDS } from "./kinds.js";
import { stopMarking } from "./marks.js";
import { app, changed, doc, select, undo } from "./store.js";
import { dropUndo, toast } from "./toast.js";

export const otherKind = (kind = app.kind) => (kind === "services" ? "bookmarks" : "services");

// A value in a shape of its own (yaml_model.py), with something in it that the
// fields don't show.
const odd = ({ raw }) => raw != null && (Array.isArray(raw) ? raw.length > 0 : typeof raw !== "object");

// Why this one can't be one of those, if it can't. Homepage sends a bookmark to the
// browser whole, and takes the keys and passwords out of widgets only for services.
function refusal(item, kind) {
  const name = item.name.trim() || "One with no name";
  if (!item.name.trim()) return `${name} needs a name first`;
  if (!isPlain(item) || odd(item)) return `${name} is written in a way only ${doc().cfg.file} can have`;
  if (kind === "services") return null;
  if (!item.config.href) return `${name} has no address, which a bookmark needs`;
  if (item.config.widget || item.config.widgets) return `${name} has a widget, which a bookmark can't have`;
  return null;
}

// Where each goes: the group asked for; or the one named as its own is, made if
// there is none.
function homesFor(to, gid) {
  const made = new Map();
  return ({ group }) => {
    const name = group.name.trim() || `My ${to.cfg.items}`;
    const home = gid ? to.group(gid) : to.homes().find((each) => each.name.trim().toLowerCase() === name.toLowerCase());
    if (home) return { gid: home.id, name: home.name, made: false };
    if (!made.has(name)) made.set(name, newId());
    return { gid: made.get(name), name, made: true };
  };
}

function crossingOf(found, from, to, gid) {
  const homeOf = homesFor(to, gid);
  const there = found.map((at) => {
    const { raw: _, ...item } = structuredClone(at.item);
    return { ...homeOf(at), index: Infinity, item };
  });
  const here = found.map(({ group, index, item }) => ({ gid: group.id, name: group.name, made: false, index, item: structuredClone(item) }));
  return { [from.kind]: here, [to.kind]: there };
}

const said = (refused) => (refused.length > 1
  ? `${refused[0]}. ${plural(refused.length - 1, "other")} stayed too.`
  : `${refused[0]}, so it stayed.`);

function report(places, kind, refused) {
  const what = places.length === 1 ? places[0].item.name : plural(places.length, KINDS[otherKind(kind)].item);
  const homes = [...new Set(places.map((place) => place.name))];
  const where = homes.length === 1 ? `${homes[0]} in ${capital(kind)}` : capital(kind);
  toast([`Moved ${what} to ${where}.`, refused.length && said(refused)].filter(Boolean).join(" "), { action: "Undo", run: undo });
}

// Returns whether any went. gid: the group of the other file to put them in.
export function transfer(ids, kind, gid = null) {
  const from = doc();
  const to = app.docs[kind];
  if (!to.loaded) {
    toast(`${to.cfg.file} can't be read, so nothing can be moved to it.`, { error: true });
    return false;
  }
  if (ids.includes(app.selected)) select(null);
  const all = ids.map((id) => from.find(id)).filter(Boolean);
  const refused = all.map(({ item }) => refusal(item, kind)).filter(Boolean);
  const found = all.filter(({ item }) => !refusal(item, kind));
  if (!found.length) {
    if (refused.length) toast(said(refused), { error: true });
    return false;
  }
  const marked = ids.some((id) => app.marked.has(id));
  const crossing = crossingOf(found, from, to, gid);
  dropUndo();
  // As it is on the page is how it goes, a change in the panel included.
  found.forEach(({ item }) => commitDraft(item.id));
  from.change(null, (groups) => take(groups, crossing[from.kind]), crossing);
  follow(crossing, from, to);
  changed("edit");
  if (marked) stopMarking();
  report(crossing[kind], kind, refused);
  return true;
}

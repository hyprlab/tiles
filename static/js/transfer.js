/* A service made a bookmark, or a bookmark a service, or a whole section of them:
 * the same entries in the other file, with every setting they had, so they can go
 * back as they were. What the other kind can't be stays where it is, and the
 * message says why. */
import { follow, take } from "./crossing.js";
import { newId } from "./doc.js";
import { plural } from "./dom.js";
import { commitDraft } from "./drafts.js";
import { capital, isPlain } from "./kinds.js";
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

const headOf = ({ items: _, ...head }) => structuredClone(head);

// Where those of a group go: the group asked for; or the one named as theirs is, made
// if there is none. whole: the group itself goes, with all that was written in it.
function homesFor(to, gid, whole) {
  const homes = new Map();   // group -> { head, index, goes }
  return (group) => {
    if (homes.has(group)) return homes.get(group);
    const name = group.name.trim() || `My ${to.cfg.items}`;
    const same = (head) => head.name.trim().toLowerCase() === name.toLowerCase();
    const home = gid ? to.group(gid) : to.homes().find(same);
    const made = [...homes.values()].find(({ head }) => same(head));
    homes.set(group, home ? { head: headOf(home), index: Infinity, goes: false }
      : made || { head: { ...(whole ? headOf(group) : {}), id: newId(), name }, index: Infinity, goes: true });
    return homes.get(group);
  };
}

const unique = (list) => [...new Set(list)];

// section: the group that is moved, when it is a whole one.
function crossingOf(found, from, to, { gid, section }) {
  const left = section && section.items.length > found.length;
  const homeOf = homesFor(to, gid, section && !left);
  const groups = unique([...(section ? [section] : []), ...found.map(({ group }) => group)]);
  // What was written beside its items can't be in a group that is there already.
  const goes = (group) => group === section && !(group.extra && !homeOf(group).goes);
  return {
    [from.kind]: {
      groups: groups.map((group) => ({ head: headOf(group), index: from.groups.indexOf(group), goes: goes(group) })),
      places: found.map(({ group, index, item }) => ({ gid: group.id, index, item: structuredClone(item) })),
    },
    [to.kind]: {
      groups: unique(groups.map(homeOf)),
      places: found.map(({ group, item }) => {
        const { raw: _, ...sent } = structuredClone(item);
        return { gid: homeOf(group).head.id, index: Infinity, item: sent };
      }),
    },
  };
}

const said = (refused) => (refused.length > 1
  ? `${refused[0]}. ${plural(refused.length - 1, "other")} stayed too.`
  : `${refused[0]}, so it stayed.`);

// What went, in words: a section, some of it, or the items.
function nameOf(found, refused, section) {
  const { item } = doc().cfg;
  if (!section) return found.length === 1 ? found[0].item.name : plural(found.length, item);
  const name = section.name || `the ${doc().cfg.group}`;
  if (refused.length) return `${plural(found.length, item)} of ${name}`;
  return found.length ? `${name} and its ${plural(found.length, item)}` : name;
}

function report(what, { groups }, kind, refused, section) {
  const [{ head }] = groups;
  const renamed = !section || head.name !== section.name;
  const where = groups.length === 1 && renamed ? `${head.name} in ${capital(kind)}` : capital(kind);
  toast([`Moved ${what} to ${where}.`, refused.length && said(refused)].filter(Boolean).join(" "), { action: "Undo", run: undo });
}

function refuse(why) {
  toast(why, { error: true });
  return false;
}

// Both files in one step. Returns whether any went.
function send(ids, kind, { gid = null, section = null }) {
  const from = doc();
  const to = app.docs[kind];
  if (!to.loaded) return refuse(`${to.cfg.file} can't be read, so nothing can be moved to it.`);
  const all = ids.map((id) => from.find(id)).filter(Boolean);
  const refused = all.map(({ item }) => refusal(item, kind)).filter(Boolean);
  const found = all.filter(({ item }) => !refusal(item, kind));
  if (!found.length && refused.length) return refuse(said(refused));
  if (!found.length && !section) return false;
  const marked = ids.some((id) => app.marked.has(id));
  const what = nameOf(found, refused, section);
  const crossing = crossingOf(found, from, to, { gid, section });
  dropUndo();
  // As it is on the page is how it goes, a change in the panel included.
  found.forEach(({ item }) => commitDraft(item.id));
  from.change(null, (groups) => take(groups, crossing[from.kind]), crossing);
  follow(crossing, from, to);
  changed("edit");
  if (marked) stopMarking();
  report(what, crossing[kind], kind, refused, section);
  return true;
}

// Returns whether any went. gid: the group of the other file to put them in.
export function transfer(ids, kind, gid = null) {
  if (ids.includes(app.selected)) select(null);
  return send(ids, kind, { gid });
}

// A whole section, or category. It goes to the end of the other file, or in with the
// one of its name there, or the one asked for. What can't go keeps it here.
export function transferSection(id, kind, gid = null) {
  const { group: word, items: words } = doc().cfg;
  if (doc().group(id).type === "raw") return refuse(`This ${word} holds settings rather than a list of ${words}, so it stayed.`);
  if (doc().group(id).items.some((item) => item.id === app.selected)) select(null);
  const section = doc().group(id);
  return send(section.items.map((item) => item.id), kind, { gid, section });
}

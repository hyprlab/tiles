/* Items, or a whole group of them, that went from one file to the other. Each file
 * has its own history, so the move is a step in both, with the same `crossing` on
 * it: going back over it in one takes the other along. Items keep their ids on both
 * sides.
 *
 * crossing: { services: side, bookmarks: side }, what each file has when it has them.
 * side: { groups: [{ head, index, goes }], places: [{ gid, index, item }] }; head: a
 * group without its items; goes: it comes and goes with them. */

export function put(groups, { groups: homes, places }) {
  homes.filter(({ head }) => !groups.some((group) => group.id === head.id))
    .forEach(({ head, index }) => groups.splice(index, 0, { ...structuredClone(head), items: [] }));
  for (const { gid, index, item } of places) {
    if (groups.some((group) => group.items.some((each) => each.id === item.id))) continue;
    groups.find((group) => group.id === gid).items.splice(index, 0, structuredClone(item));
  }
}

// A group that goes stays after all while something is left in it.
export function take(groups, { groups: homes, places }) {
  const ids = new Set(places.map(({ item }) => item.id));
  groups.forEach((group) => { group.items = group.items.filter((item) => !ids.has(item.id)); });
  const going = new Set(homes.filter((home) => home.goes).map(({ head }) => head.id));
  groups.splice(0, groups.length, ...groups.filter((group) => group.items.length || !going.has(group.id)));
}

// An empty group is known by itself.
const holds = (d, { groups, places }) => (places.length
  ? places.some(({ item }) => d.find(item.id))
  : groups.some(({ head, goes }) => goes && d.group(head.id)));

// `front` has just gone over the crossing: the items are to be in one file only.
// The other goes over it too if nothing was done there since; else only the items
// come or go, and what was done since stays.
export function follow(crossing, front, other) {
  const here = holds(front, crossing[front.kind]);
  const side = crossing[other.kind];
  if (here !== holds(other, side)) return;
  if (other.past.at(-1)?.crossing === crossing) other.undo();
  else if (other.future.at(-1)?.crossing === crossing) other.redo();
  else other.change(null, (groups) => (here ? take : put)(groups, side), crossing);
}

// Whether writing `d` now would leave something in neither file: what has left it
// is in the other, but not in what would be written there (`written`, its groups).
export function wouldLose(d, other, written) {
  const kept = new Set(written.flatMap((group) => group.items.map((item) => item.id)));
  return d.saved.some((group) => group.items.some(({ id }) => !d.find(id) && other.find(id) && !kept.has(id)));
}

// Whether `d` is to have something that the other's file still has: written first.
export const receives = (d, other) => other.saved.some((group) => group.items.some(({ id }) => d.find(id) && !other.find(id)));

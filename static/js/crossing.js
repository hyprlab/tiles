/* Items that went from one file to the other. Each file has its own history, so
 * the move is a step in both, with the same `crossing` on it: going back over it
 * in one takes the other along. The items keep their ids on both sides.
 *
 * crossing: { services: [place], bookmarks: [place] }, where each file has them
 * when it has them. place: { gid, name, made, index, item }; made: the group was
 * made for them. */

export function put(groups, places) {
  for (const { gid, name, index, item } of places) {
    if (groups.some((group) => group.items.some((each) => each.id === item.id))) continue;
    let home = groups.find((group) => group.id === gid);
    if (!home) groups.push(home = { id: gid, name, items: [] });
    home.items.splice(index, 0, structuredClone(item));
  }
}

export function take(groups, places) {
  const ids = new Set(places.map(({ item }) => item.id));
  groups.forEach((group) => { group.items = group.items.filter((item) => !ids.has(item.id)); });
  const made = new Set(places.filter((place) => place.made).map((place) => place.gid));
  groups.splice(0, groups.length, ...groups.filter((group) => group.items.length || !made.has(group.id)));
}

const holds = (d, places) => places.some(({ item }) => d.find(item.id));

// `front` has just gone over the crossing: the items are to be in one file only.
// The other goes over it too if nothing was done there since; else only the items
// come or go, and what was done since stays.
export function follow(crossing, front, other) {
  const here = holds(front, crossing[front.kind]);
  const places = crossing[other.kind];
  if (here !== holds(other, places)) return;
  if (other.past.at(-1)?.crossing === crossing) other.undo();
  else if (other.future.at(-1)?.crossing === crossing) other.redo();
  else other.change(null, (groups) => (here ? take : put)(groups, places), crossing);
}

// Whether writing `d` now would leave something in neither file: what has left it
// is in the other, but not in what would be written there (`written`, its groups).
export function wouldLose(d, other, written) {
  const kept = new Set(written.flatMap((group) => group.items.map((item) => item.id)));
  return d.saved.some((group) => group.items.some(({ id }) => !d.find(id) && other.find(id) && !kept.has(id)));
}

// Whether `d` is to have something that the other's file still has: written first.
export const receives = (d, other) => other.saved.some((group) => group.items.some(({ id }) => d.find(id) && !other.find(id)));

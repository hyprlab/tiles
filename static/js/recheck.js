/* Asking again at once, rather than waiting for the next round: one service's
 * checks and what it was matched to, from Peek, or everything on the dashboard,
 * from the bar. A container is asked of its machine; a device is looked for on its
 * network, which takes longer. */
import { api, apiLines } from "./api.js";
import { addStatus, setStatus } from "./dashboard.js";
import { loadFound, model } from "./found.js";
import { changed } from "./store.js";
import { toastError } from "./toast.js";

const LOOK = { container: "/api/dynamic/scan", device: "/api/dynamic/refresh" };

// Every check's answer from a round begun within that many seconds (the server's
// own choice without one), each drawn as it comes in; then() runs after each.
export function followStatus(within, then = () => {}) {
  const url = within === undefined ? "/api/dashboard/status" : `/api/dashboard/status?within=${within}`;
  return apiLines(url, (part) => { addStatus(part); then(); });
}

// which: { group, name, found } for one service, or nothing for all of them.
export async function checkAgain(which) {
  const source = which ? which.found && which.found.source : model.machines.length && "device";
  const asking = which ? api("/api/dashboard/status", { body: { group: which.group, name: which.name } }).then(setStatus) : followStatus(0);
  try {
    await Promise.all([asking, source ? api(LOOK[source], { method: "POST" }) : null]);
    if (source) await loadFound();
    changed("status");
  } catch (err) {
    toastError(err);
  }
}

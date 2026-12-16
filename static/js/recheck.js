/* Asking again at once, rather than waiting for the next round: one service's
 * checks and what it was matched to, from Peek, or everything on the dashboard,
 * from the bar. A container is asked of its machine; a device is looked for on its
 * network, which takes longer. */
import { api } from "./api.js";
import { setStatus } from "./dashboard.js";
import { loadFound, model } from "./found.js";
import { changed } from "./store.js";
import { toastError } from "./toast.js";

const LOOK = { container: "/api/dynamic/scan", device: "/api/dynamic/refresh" };

// which: { group, name, found } for one service, or nothing for all of them.
export async function checkAgain(which) {
  const source = which ? which.found && which.found.source : model.machines.length && "device";
  try {
    const [status] = await Promise.all([
      api("/api/dashboard/status", { body: which ? { group: which.group, name: which.name } : {} }),
      source ? api(LOOK[source], { method: "POST" }) : null,
    ]);
    setStatus(status);
    if (source) await loadFound();
    changed("status");
  } catch (err) {
    toastError(err);
  }
}

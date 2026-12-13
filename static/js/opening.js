/* Which view the app opens on when the address doesn't say: chosen in Settings >
 * Appearance for everyone who signs in (opening.py), and told to the page as it
 * is served. */
import { api } from "./api.js";
import { $ } from "./dom.js";
import { toastError } from "./toast.js";

const root = document.documentElement;
const select = $("#opens-on");

// "last", for wherever this browser was, or one of the views in the bar.
export const opensOn = () => root.dataset.opens || "last";

select.value = opensOn();
select.addEventListener("change", () => api("/api/opening", { body: { view: select.value } })
  .then(({ view }) => { root.dataset.opens = view; })
  .catch((err) => { toastError(err); select.value = opensOn(); }));

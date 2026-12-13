/* What the Dynamic Dashboard's setup is showing: every change is sent at once, and
 * the answer is everything as it now is, which each step draws again. */
import { api } from "./api.js";
import { setModel } from "./dynamic.js";
import { toastError } from "./toast.js";

export let data = null;
const listeners = [];
export const onData = (fn) => listeners.push(fn);

function take(found) {
  data = found;
  setModel(found);
  listeners.forEach((fn) => fn());
  return found;
}

export const loadSetup = () => api("/api/dynamic/setup").then(take);

// Resolves to the answer, or to false if it was refused; said: what to do with a
// refusal, if not the usual.
export function send(url, options, said = toastError) {
  return api(url, options).then(take, (err) => { said(err); return false; });
}

/* What the Dynamic Dashboard's setup is showing: every change is sent at once, and
 * the answer is everything as it now is, which each step draws again. */
import { api } from "./api.js";
import { h } from "./dom.js";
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

// Where an app can be put: by itself among the automatic sections, or in one of
// the manual ones. sections: as the server listed them.
export function placeChoices(found, sections) {
  const name = (sections.find((each) => each.id === found.auto.section) || {}).name || "Unassigned";
  const manual = sections.filter((each) => each.manual);
  return {
    choices: [["", `Automatic: ${name}`], ...manual.map((each) => [each.id, each.name])],
    value: manual.some((each) => each.id === found.pinned.section) ? found.pinned.section : "",
    none: !manual.length,
  };
}

// "services.yaml" beside an app that is in one of Homepage's files, and where.
export function fileChip(found) {
  if (!found.static) return null;
  const file = `${found.static.kind}.yaml`;
  return h("span", { class: "chip", title: `In ${file}, under ${found.static.group}` }, file);
}

// The values the apps have for one thing, each once, in order.
export const valuesOf = (pick) => [...new Set(data.apps.map(pick).filter(Boolean))].sort((a, b) => a.localeCompare(b));

// The Compose stacks of two apps or more, and those already ticked: a stack of
// one app is no different from the app.
export function sharedStacks(ticked) {
  const stacks = data.apps.filter((found) => !found.hidden).map((found) => found.stack).filter(Boolean);
  return valuesOf((found) => found.stack).filter((stack) => ticked.includes(stack) || stacks.filter((each) => each === stack).length > 1);
}

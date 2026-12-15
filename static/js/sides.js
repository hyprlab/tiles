/* The panels on the right of the page take turns, so the sections keep their
 * room: Found services, Notifications, Customize, and the panel a service is
 * edited in. Each says how it closes; one opening closes the rest. */
import { app, select } from "./store.js";

const closers = new Map([["service", () => { if (app.selected) select(null); }]]);

export const side = (name, close) => closers.set(name, close);

export function claim(name) {
  closers.forEach((close, other) => { if (other !== name) close(); });
}

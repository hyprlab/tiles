/* Peek: the card shown by a link on the dashboard while the pointer rests on it or
 * the keyboard is on it (peek.js), unless Settings > Dashboard turns it off: where
 * it goes, and everything asked of it, each with its answer. The link itself says
 * only the worst of them. */
import { config as dashboard } from "./dashboard-config.js";
import { isPlain } from "./kinds.js";
import { peeks } from "./peek.js";

// Beside the link, to the right unless the window ends there; on a phone, where
// there is no room beside it, under it or over it.
const phone = window.matchMedia("(max-width: 760px)");
const SIDES = () => (phone.matches ? ["below", "above"] : ["right", "left", "below", "above"]);

const where = (found) => (found.source === "device" ? "on your network" : `on ${found.where}`);

// What the server says of each check services.yaml asks for (probes.py).
function asked(config, status) {
  const answer = (kind, key) => (status ? status[kind][key] : null);
  const fact = (label, what, found) => ({ label, value: `${what}: ${found ? found.text : "Not asked yet"}`, up: found ? found.up : null });
  const server = config.server ? ` on ${config.server}` : "";
  return [
    config.ping && fact("Ping", config.ping, answer("ping", String(config.ping))),
    config.siteMonitor && fact("Site monitor", config.siteMonitor, answer("site", String(config.siteMonitor))),
    config.container && fact("Container", `${config.container}${server}`, answer("container", `${config.server || ""}/${config.container}`)),
  ].filter(Boolean);
}

// What Tiles knows of it by itself: the container or device it is, or whether its
// address answers (found.js).
function known(entry) {
  if (!entry) return [];
  const { found, state, checked } = entry;
  if (found) {
    return [
      { label: "Found", value: `${found.name}, ${where(found)}` },
      { label: "State", value: state.text, up: state.up },
      { label: "Image", value: found.image },
    ];
  }
  if (checked === false) return [{ label: "Address check", value: "Off for this one" }];
  return checked ? [{ label: "Address check", value: state.detail || "Not asked yet", up: state.detail ? state.up : null }] : [];
}

// tileOf(cell): { item, name, entry, status } for a link's cell, or nothing.
export function dashPeeks(root, tileOf) {
  return peeks(root, {
    id: "dash-peek",
    // The link and its pencil, which may cover much of it.
    selector: ".dash-cell",
    sides: SIDES,
    lookup: (el) => {
      const tile = dashboard.peek && tileOf(el);
      if (!tile) return null;
      const config = isPlain(tile.item) ? tile.item.config : {};
      return {
        icon: config.icon,
        name: tile.name,
        about: config.description,
        facts: [
          { label: "Address", value: config.href },
          ...asked(config, tile.status),
          ...known(tile.entry),
          { label: "Widget", value: config.widget && config.widget.type },
        ],
      };
    },
  });
}

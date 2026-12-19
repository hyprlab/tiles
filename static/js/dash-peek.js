/* Peek: the card shown by a link on the dashboard while the pointer rests on it or
 * the keyboard is on it (peek.js), unless Settings > Dashboard turns it off: where
 * it goes, and everything asked of it, each with its answer. The link itself says
 * only the worst of them. */
import { config as dashboard } from "./dashboard-config.js";
import { factsOf } from "./found.js";
import { isPlain } from "./kinds.js";
import { peeks } from "./peek.js";

// Beside the link, to the right unless the window ends there; on a phone, where
// there is no room beside it, under it or over it.
const phone = window.matchMedia("(max-width: 760px)");
const SIDES = () => (phone.matches ? ["below", "above"] : ["right", "left", "below", "above"]);
const WIDEST = 280;   // px it needs at least, so small tiles have it span two or more

// The tiles in line beside the link, nearest first, as many as it takes to be wide
// enough: what they span, from the edge of the first to the far edge of the last.
// Nothing, if there aren't enough.
function spanned(columns, from, toward) {
  const near = toward > 0 ? (box) => box.left - from : (box) => from - box.right;
  const lined = columns.filter((box) => near(box) >= 0).sort((a, b) => near(a) - near(b));
  const end = lined.findIndex((box) => Math.abs(toward > 0 ? box.right - lined[0].left : lined[0].right - box.left) >= WIDEST);
  if (end < 0) return undefined;
  const last = lined[end];
  return toward > 0 ? { left: lined[0].left, right: last.right } : { left: last.left, right: lined[0].right };
}

// In line with the tiles: over the ones beside the link, its top on the link's,
// with their corners and padding. Where there are none, as wide as the link.
function fit(cell, at) {
  const seen = new Map();
  for (const each of cell.closest(".dashboard").querySelectorAll(".dash-cell")) {
    const box = each.getBoundingClientRect();
    if (box.width) seen.set(`${Math.round(box.left)}:${Math.round(box.right)}`, box);
  }
  const columns = [...seen.values()];
  const look = getComputedStyle(cell.querySelector(".dash-tile") || cell);
  return {
    span: { right: spanned(columns, at.right, 1), left: spanned(columns, at.left, -1) },
    width: Math.min(Math.max(at.width, WIDEST), innerWidth - 16),
    minHeight: at.height,
    top: at.top,
    vars: { "--peek-radius": look.borderTopLeftRadius, "--peek-pad": `max(12px, ${look.paddingLeft})` },
  };
}

// What the server says of each check services.yaml asks for (probes.py), in the order
// of the chips on the link: the ping last.
function asked(config, status) {
  const answer = (kind, key) => (status ? status[kind][key] : null);
  const fact = (label, what, found) => ({ label, value: `${what}: ${found ? found.text : "Not asked yet"}`, up: found ? found.up : null });
  const server = config.server ? ` on ${config.server}` : "";
  return [
    config.siteMonitor && fact("Site monitor", config.siteMonitor, answer("site", String(config.siteMonitor))),
    config.container && fact("Container", `${config.container}${server}`, answer("container", `${config.server || ""}/${config.container}`)),
    config.ping && fact("Ping", config.ping, answer("ping", String(config.ping))),
  ].filter(Boolean);
}

// What Tiles knows of it by itself: the container or device it was matched to, where,
// and how it is doing, as the panel says it (found.js). Its status is the first chip,
// so it comes last here, just before the checks.
function known(entry) {
  const found = entry && entry.found;
  return found ? [
    ...factsOf(found).map(([label, value]) => ({ label, value })),
    { label: "Image", value: found.image },
    { label: "Status", value: entry.state.text && (entry.show === false && found.source !== "device" ? `${entry.state.text}, not shown on the tile` : entry.state.text), up: entry.state.up },
  ] : [];
}

// tileOf(cell): { item, name, entry, status, checked, recheck } for a link's cell, or nothing.
export function dashPeeks(root, tileOf) {
  return peeks(root, {
    id: "dash-peek",
    // The link and its pencil, which may cover much of it.
    selector: ".dash-cell",
    sides: SIDES,
    fit,
    live: true,
    lookup: (el) => {
      const tile = dashboard.peek && tileOf(el);
      if (!tile) return null;
      const config = isPlain(tile.item) ? tile.item.config : {};
      return {
        icon: config.icon,
        name: tile.name,
        about: config.description,
        action: tile.recheck && { label: "Refresh status", run: tile.recheck },
        facts: [
          { label: "Address", value: config.href },
          ...known(tile.entry),
          ...(tile.checked ? asked(config, tile.status) : []),
          { label: "Widget", value: config.widget && config.widget.type },
        ],
      };
    },
  });
}

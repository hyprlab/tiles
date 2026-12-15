/* A card with everything known about an entry or something found, shown by its
 * chip in "Your services" while the pointer rests on it or the keyboard is on it,
 * for when the name alone does not say which it is. Gone the moment a chip is
 * picked up. */
import { h, setChildren } from "./dom.js";
import { paint } from "./icon-render.js";
import { isHidden } from "./setup-offer.js";

const WAIT = 350;   // ms the pointer rests before it shows
const GAP = 8;
let card = null;
let timer = null;
let holding = false;   // a chip is pressed, and may be on its way somewhere
let find = () => null;

function made(root) {
  if (card) return card;
  card = h("div", { class: "peek", popover: "manual", role: "tooltip", id: "app-peek" });
  root.append(card);
  return card;
}

// A device on the network: how much of it it is, and where.
const device = (found) => (found.level ? [
  ["Device", found.level === "endpoint" ? "Something people use" : "Part of the network"],
  ["IP", found.ip],
  ["MAC", found.mac],
] : []);

const ofFound = (found) => [
  ["Address", found.href || "None"],
  ["On", found.where],
  ...device(found),
  ["Container", found.container],
  ["Image", found.image],
];

function ofEntry({ item, group, row }) {
  const found = row && row.found;
  return [
    ["Address", (item.config && item.config.href) || "None"],
    ["Group", group.name],
    ["Is", found ? `${found.name}, on ${found.where}` : "Nothing found"],
    ["Kept up to date", found ? (row.keep ? "Yes" : "No") : ""],
    ...(found ? device(found) : []),
  ];
}

// Label and value, for whatever is known.
const facts = (thing) => [...(thing.found ? ofFound(thing.found) : ofEntry(thing)), ["Status", thing.state && thing.state.text]]
  .filter(([, value]) => value);

function fill(thing) {
  const plate = h("span", { class: "plate", "aria-hidden": "true" });
  paint(plate, thing.icon, thing.name.slice(0, 1));
  const about = thing.found ? thing.found.description : thing.item.config && thing.item.config.description;
  const rows = facts(thing).flatMap(([label, value]) => [h("dt", {}, label), h("dd", { class: label === "Status" ? "peek-state" : null }, value)]);
  setChildren(card, [
    h("div", { class: "peek-head" }, plate, h("div", {}, h("strong", {}, thing.name || "Untitled"), about && h("p", { class: "note" }, about))),
    h("dl", {}, ...rows),
    thing.found && isHidden(thing.found) && h("p", { class: "note peek-hidden" }, "Hidden: it serves the others"),
  ].filter(Boolean));
  card.dataset.up = thing.state ? String(thing.state.up) : "null";
}

// Under the chip, or over it when there is no room below, and always on screen.
function place(chip) {
  const at = chip.getBoundingClientRect();
  const { width, height } = card.getBoundingClientRect();
  const below = at.bottom + GAP + height <= innerHeight - GAP;
  card.style.top = `${below ? at.bottom + GAP : Math.max(GAP, at.top - GAP - height)}px`;
  card.style.left = `${Math.min(Math.max(GAP, at.left), innerWidth - width - GAP)}px`;
}

export function hide() {
  clearTimeout(timer);
  timer = null;
  if (card && card.matches(":popover-open")) card.hidePopover();
}

function show(chip) {
  const thing = find(chip);
  if (!thing || holding || !chip.isConnected) return;
  fill(thing);
  if (!card.matches(":popover-open")) card.showPopover();
  place(chip);
}

const chipOf = (target) => target instanceof Element && target.closest(".app-chip");

// Every chip under root, now and later. lookup: what a chip is.
export function peeks(root, lookup) {
  made(root);
  find = lookup;
  root.addEventListener("pointerover", (e) => {
    const chip = chipOf(e.target);
    if (!chip || chip === chipOf(e.relatedTarget) || e.pointerType === "touch") return;
    hide();
    timer = setTimeout(() => show(chip), WAIT);
  });
  root.addEventListener("pointerout", (e) => {
    if (chipOf(e.target) && chipOf(e.target) !== chipOf(e.relatedTarget)) hide();
  });
  root.addEventListener("pointerdown", (e) => { if (chipOf(e.target)) { holding = true; hide(); } });
  document.addEventListener("pointerup", () => { holding = false; });
  root.addEventListener("focusin", (e) => {
    const chip = chipOf(e.target);
    if (chip && chip.matches(":focus-visible")) show(chip);
  });
  root.addEventListener("focusout", hide);
  root.addEventListener("scroll", hide, true);
  root.addEventListener("close", hide);
}

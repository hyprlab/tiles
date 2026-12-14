/* A card with everything known about an app, shown by its chip in the sorter
 * while the pointer rests on it or the keyboard is on it, for when the name alone
 * does not say which app it is. Gone the moment a chip is picked up. */
import { h, setChildren } from "./dom.js";
import { paint } from "./icon-render.js";
import { typeWords } from "./dynamic.js";
import { data } from "./setup-data.js";

const WAIT = 350;   // ms the pointer rests before it shows
const GAP = 8;
let card = null;
let timer = null;
let holding = false;   // a chip is pressed, and may be on its way somewhere

function made(root) {
  if (card) return card;
  card = h("div", { class: "peek", popover: "manual", role: "tooltip", id: "app-peek" });
  root.append(card);
  return card;
}

const nameOf = (list, id) => (list.find((each) => each.id === id) || {}).name;

const typeOf = (found) => (found.pinned.category ? nameOf(data.categories, found.category) : typeWords(found, found.category));

// A device on the network: how much of it it is, and where.
const device = (found) => (found.level ? [
  ["Device", found.level === "endpoint" ? "Something people use" : "Part of the network"],
  ["IP", found.ip],
  ["MAC", found.mac],
] : []);

// Label and value, for whatever is known.
function facts(found) {
  const file = found.static && `${found.static.kind}.yaml, under ${found.static.group}`;
  return [
    ["Address", found.href || "None"],
    ["Type", typeOf(found) || "Not known"],
    ["Machine", found.where || (found.container || found.ip ? "" : "Not on a machine")],
    ...device(found),
    ["Container", found.container],
    ["Image", found.image],
    ["In", file],
    ["Status", found.state && found.state.text],
  ].filter(([, value]) => value);
}

function fill(found) {
  const plate = h("span", { class: "plate", "aria-hidden": "true" });
  paint(plate, found.icon, found.abbr || found.name.slice(0, 1));
  const rows = facts(found).flatMap(([label, value]) => [h("dt", {}, label), h("dd", { class: label === "Status" ? "peek-state" : null }, value)]);
  setChildren(card, [
    h("div", { class: "peek-head" }, plate,
      h("div", {}, h("strong", {}, found.name), found.description && h("p", { class: "note" }, found.description))),
    h("dl", {}, ...rows),
    found.hidden && h("p", { class: "note peek-hidden" }, "Hidden from the dashboard"),
  ].filter(Boolean));
  card.dataset.up = found.state ? String(found.state.up) : "null";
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
  const found = data.apps.find((each) => each.key === chip.dataset.key);
  if (!found || holding || !chip.isConnected) return;
  fill(found);
  if (!card.matches(":popover-open")) card.showPopover();
  place(chip);
}

const chipOf = (target) => target instanceof Element && target.closest(".app-chip");

// Every chip under root, now and later.
export function peeks(root) {
  made(root);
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

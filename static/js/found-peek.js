/* The card shown beside a chip in Found services while the pointer rests on it or
 * the keyboard is on it (peek.js): everything known about what was found, for when
 * the name alone does not say which it is. */
import { isHidden } from "./found-kinds.js";
import { peeks as peek } from "./peek.js";

let card = { hide: () => {} };

// A device on the network: how much of it it is, and where.
const device = (found) => (found.level ? [
  { label: "Device", value: found.level === "endpoint" ? "Something people use" : "Part of the network" },
  { label: "IP", value: found.ip },
  { label: "MAC", value: found.mac },
] : []);

const facts = ({ found, state }) => [
  { label: "Address", value: found.href || "None" },
  { label: "On", value: found.where },
  ...device(found),
  { label: "Container", value: found.container },
  { label: "Image", value: found.image },
  { label: "Status", value: state && state.text, up: state ? state.up : null },
];

const said = (thing) => thing && {
  icon: thing.icon,
  name: thing.name,
  about: thing.found.description,
  facts: facts(thing),
  notes: isHidden(thing.found) ? ["Hidden: it serves the others"] : [],
};

export const hide = () => card.hide();

// To the left of the chip, over the page, where it covers none of the others;
// under it when there is no room there. lookup: what a chip is.
export function peeks(root, lookup) {
  card = peek(root, { id: "app-peek", selector: ".app-chip", lookup: (chip) => said(lookup(chip)), sides: ["left", "below"] });
}

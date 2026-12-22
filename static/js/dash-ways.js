/* The two ways in of a service whose site monitor looks at another address than its
 * own, such as the domain of what it reaches by its IP address: its link parts in two,
 * its address on the left and the site monitor's on the right. */
import { config } from "./dashboard-config.js";
import { $, h, setAttributes, setChildren, svg } from "./dom.js";

function webAddress(text) {
  try {
    const url = new URL(text);
    return /^https?:$/.test(url.protocol) ? url : null;
  } catch { return null; }
}

// Its address and its site monitor's, or nothing. Another page of the same place,
// such as /health, is there to be checked and is no other way in.
function waysOf(c) {
  const ways = [webAddress(c.href), webAddress(c.siteMonitor)];
  return ways.every(Boolean) && ways[0].origin !== ways[1].origin ? ways : null;
}

const isNumbers = ({ hostname }) => /^[\d.]+$|^\[/.test(hostname);
// A long one wraps after a dot, not within a word.
const wrapped = (text) => text.split(/(?<=\.)/).flatMap((part) => [h("wbr"), part]);

// The left one is the link's own again, so the keyboard and a screen reader pass it by.
export const makeWays = () => h("div", { class: "dash-ways", hidden: true },
  h("div", { class: "dash-halves" },
    h("a", { class: "dash-way", rel: "noopener", tabindex: -1, "aria-hidden": "true" }),
    h("a", { class: "dash-way", rel: "noopener" })));

export function drawWays(cell, name, c) {
  const box = $(".dash-ways", cell);
  const ways = waysOf(c);
  box.hidden = !ways;
  cell.classList.toggle("has-ways", !!ways);
  if (!ways) return;
  const alike = ways[0].host === ways[1].host;   // http and https of one place
  box.querySelectorAll(".dash-way").forEach((el, i) => {
    const says = alike ? ways[i].origin : ways[i].host;
    setAttributes(el, { href: ways[i].href, target: String(c.target || config.target), "aria-label": `${name} at ${says}` });
    if (el.textContent !== says) setChildren(el, [svg(isNumbers(ways[i]) ? "server" : "globe"), h("span", {}, ...wrapped(says))]);
  });
}

// A finger can't rest on a link, so its first tap parts it and the next one chooses.
let parted = null;
let tapping = false;   // whether what comes next of the pointer is a finger's
function part(cell) {
  if (parted) parted.classList.remove("is-split");
  parted = cell;
  if (cell) cell.classList.add("is-split");
}
document.addEventListener("pointerdown", (e) => {
  tapping = e.pointerType === "touch";
  if (parted && !parted.contains(e.target)) part(null);
}, true);
// Enter is a click too, and Firefox doesn't say which it was.
document.addEventListener("keydown", () => { tapping = false; }, true);
$("#dashboard").addEventListener("click", (e) => {
  const cell = e.target.closest(".has-ways");
  if (!cell || !tapping) return;
  if (e.target.closest(".dash-tile")) { e.preventDefault(); part(cell); } else part(null);
});

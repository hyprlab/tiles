/* The small triangle from a popout to what it belongs to: a menu to its button, a
 * card to its chip. The popout says which side of the thing it is on, and the
 * triangle stands on its nearest edge, across from the thing's middle. */

const MARGIN = 14;   // px the triangle keeps from the popout's corners
export const GAP = 10;   // px between the thing and the popout, the triangle across it

const clamp = (n, low, high) => Math.min(Math.max(n, low), Math.max(low, high));

// side: where the popout is, from the thing: "below", "above", "left" or "right".
// at: the thing's box, or a point as a box of no size.
export function point(el, at, side) {
  const box = el.getBoundingClientRect();
  const across = side === "below" || side === "above";
  const middle = across ? at.left + at.width / 2 - box.left : at.top + at.height / 2 - box.top;
  el.dataset.arrow = side;
  el.style.setProperty("--arrow-at", `${clamp(middle, MARGIN, (across ? box.width : box.height) - MARGIN)}px`);
}

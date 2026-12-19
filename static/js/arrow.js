/* The small triangle from a popout to what it belongs to: a menu to its button, a
 * card to its chip. The popout says which side of the thing it is on, and the
 * triangle stands on its nearest edge, across from the thing's middle. */

const MARGIN = 14;   // px the triangle keeps from the popout's corners
export const GAP = 10;   // px between the thing and the popout, the triangle across it

// To a whole pixel of the screen, however it is scaled: between two, the popout's edge
// is drawn on one of them and the triangle, which is turned, on neither.
export const snap = (n) => Math.round(n * devicePixelRatio) / devicePixelRatio;

const clamp = (n, low, high) => Math.min(Math.max(n, low), Math.max(low, high));

// side: where the popout is, from the thing: "below", "above", "left" or "right".
// at: the thing's box, or a point as a box of no size. The popout's own is read from
// where it was put: on its way in, it is drawn a little beside that. margin: what the
// triangle keeps from its corners, when they are rounder than a card's.
export function point(el, at, side, margin = MARGIN) {
  const box = { left: parseFloat(el.style.left), top: parseFloat(el.style.top), width: el.offsetWidth, height: el.offsetHeight };
  const across = side === "below" || side === "above";
  const middle = across ? at.left + at.width / 2 - box.left : at.top + at.height / 2 - box.top;
  el.dataset.arrow = side;
  el.style.setProperty("--arrow-at", `${snap(clamp(middle, margin, (across ? box.width : box.height) - margin))}px`);
}

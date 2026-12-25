/* Copying what a box shows. */
import { toast } from "./toast.js";

// A page on a plain http:// address isn't given the clipboard. There the older
// way still copies: what is selected, as if Ctrl+C had been pressed.
function copySelected(el) {
  const selection = getSelection();
  selection.selectAllChildren(el);
  let done = false;
  try { done = document.execCommand("copy"); } catch { /* the browser won't */ }
  if (done) selection.removeAllRanges();
  return done;
}

export async function copyFrom(shown) {
  const asked = navigator.clipboard && await navigator.clipboard.writeText(shown.textContent).then(() => true, () => false);
  if (asked || copySelected(shown)) toast("Copied");
  else toast("This browser won't copy it. It is selected: press Ctrl+C.", { error: true });
}

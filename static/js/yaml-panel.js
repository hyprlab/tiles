/* The file being edited, as YAML, in a panel on the right: what a save would
 * write, kept up to date while nothing is typed. What is typed is read by the
 * server (files_api.py, parse) and applied as one edit, undone with Undo and saved
 * like any other; nothing is written from here. */
import { api } from "./api.js";
import { $, setText } from "./dom.js";
import { slidePanel } from "./panel.js";
import { widens } from "./grip.js";
import { claim, side } from "./sides.js";
import { app, doc, edit, onChange } from "./store.js";

const panel = $("#yaml-panel");
const button = $("#show-yaml");
const text = $("#yaml-text");
const error = $("#yaml-error");
let shown = "";     // the YAML as the page has it, before anything was typed
let shownKind = "";
let asked = 0;

const isOpen = () => panel.classList.contains("is-open");
const typed = () => text.value !== shown;

function mark() {
  $("#yaml-apply").disabled = !typed();
  $("#yaml-discard").disabled = !typed();
}

// What a save would write. What is typed and not applied is left alone, unless
// it is for the other file or is being thrown away.
async function fill(force = false) {
  const d = doc();
  if (!isOpen() || (typed() && !force && shownKind === d.kind)) return;
  const mine = ++asked;
  const { yaml } = await api(`${d.cfg.base}/preview`, { body: d.payload() });
  if (mine !== asked) return;
  setText($("#yaml-title"), d.cfg.file);
  setText($("#yaml-path"), d.path);
  shown = yaml;
  shownKind = d.kind;
  text.value = yaml;
  setText(error, "");
  mark();
}

// The groups typed, keeping the ids of those already there by their names, so
// only what changed shows as changed.
function adopt(d, groups) {
  const free = [...d.groups];
  return groups.map((group) => {
    const made = d.readGroup(group);
    const at = free.findIndex((was) => was.name === made.name);
    if (at < 0) return made;
    const [was] = free.splice(at, 1);
    const items = [...was.items];
    made.id = was.id;
    made.items.forEach((item) => {
      const i = items.findIndex((other) => other.name === item.name);
      if (i >= 0) item.id = items.splice(i, 1)[0].id;
    });
    return made;
  });
}

async function apply() {
  const d = doc();
  try {
    const { groups } = await api(`${d.cfg.base}/parse`, { body: { yaml: text.value } });
    edit(null, (all) => all.splice(0, all.length, ...adopt(d, groups)));
    await fill(true);
  } catch (err) {
    setText(error, err.message);
  }
}

// From the top of the file, ready to type.
function startAtTop() {
  text.setSelectionRange(0, 0);
  text.scrollTo(0, 0);
  text.focus({ preventScroll: true });
}

// One panel on the right at a time (sides.js).
function setOpen(open) {
  if (open === isOpen()) return;
  if (open) claim("yaml");
  slidePanel(panel, open, null);
  button.setAttribute("aria-pressed", String(open));
  if (open) fill(true).then(startAtTop).catch((err) => setText(error, err.message));
}

export const toggleYaml = () => setOpen(!isOpen());

// Two spaces for Tab, as YAML is indented; Ctrl+Enter or Ctrl+S applies.
function onKey(e) {
  const command = e.ctrlKey || e.metaKey;
  if (command && (e.key === "Enter" || e.key.toLowerCase() === "s")) {
    e.preventDefault();
    e.stopPropagation();
    if (typed()) apply();
  } else if (e.key === "Tab" && !e.shiftKey && !command) {
    e.preventDefault();
    text.setRangeText("  ", text.selectionStart, text.selectionEnd, "end");
    mark();
  }
}

side("yaml", () => setOpen(false));
widens(panel, $("#yaml-grip"), "hg-yaml-width");
onChange((why) => {
  if (isOpen() && (app.selected || app.dashboard)) setOpen(false);
  else if (["edit", "history", "load", "saved", "kept"].includes(why)) fill().catch(() => { /* said when applied */ });
});
text.addEventListener("input", mark);
text.addEventListener("keydown", onKey);
$("#yaml-apply").addEventListener("click", apply);
$("#yaml-discard").addEventListener("click", () => fill(true));
$("#yaml-close").addEventListener("click", () => setOpen(false));

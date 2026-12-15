/* A backup beside the file as it is now. */
import { $, h, plural, setText } from "./dom.js";
import { diffLines, shorten } from "./diff.js";

const dialog = $("#review");
const body = $("#review-body");
const SIGN = { add: "+", del: "−", same: "" };

const row = (kind, mark, text) => h("div", { class: kind }, h("span", {}, mark), h("span", {}, text));

const drawDiff = (before, now) => h("div", { class: "diff" }, shorten(diffLines(before, now)).map(([kind, text]) =>
  kind === "gap" ? row("gap", "", `${plural(text, "line")} the same`) : row(kind, SIGN[kind], text)));

function open(title, path, content) {
  setText($("#review-title"), title);
  body.replaceChildren(h("p", { class: "review-file" }, path), content);
  dialog.showModal();
  body.scrollTo(0, 0);
}

// A backup beside the file as it is now.
export function openComparison(title, path, before, now) {
  open(title, path, before === now ? h("p", { class: "review-none" }, "It's the same as the file now.") : drawDiff(before, now));
}

/* Settings > Punchdown: the link that connects it, whether it asks, and whether
 * it may change services here. The server shows a link once: it keeps a hash. */
import { api } from "./api.js";
import { copyFrom } from "./clipboard.js";
import { $, h, plural, setChildren, setText } from "./dom.js";
import { toastError } from "./toast.js";

const link = $("#punchdown-link");

function lastAsked({ asked }) {
  if (asked === null) return "Not connected yet";
  if (asked < 90) return "Connected";
  return asked < 5400 ? `Last asked ${plural(Math.round(asked / 60), "minute")} ago` : `Last asked ${plural(Math.round(asked / 3600), "hour")} ago`;
}

function row(state) {
  const where = state.app ? h("a", { class: "textlink", href: state.app, target: "_blank", rel: "noopener" }, state.app) : null;
  return h("div", { class: "row" }, h("div", { class: "machine-facts" }, h("strong", {}, "Punchdown"), h("span", { class: "note" }, lastAsked(state)), where),
    h("button", { type: "button", class: "btn btn--xs", onclick: () => change({ url: "/api/punchdown", method: "DELETE" }) }, "Disconnect"));
}

function draw(state) {
  setChildren($("#punchdown-row"), state.made ? [row(state)] : []);
  $("#punchdown-row").hidden = $("#punchdown-more").hidden = !state.made;
  $("#punchdown-may-change").checked = state.may_change;
  setText($("#punchdown-make span"), state.made ? "Make a new link" : "Make a connection link");
  setText(link, state.link || "");
  $("#punchdown-link-shown").hidden = $("#punchdown-next").hidden = !state.link;
}

const change = ({ url, ...how }) => api(url, how).then(draw).catch(toastError);

export const drawPunchdown = () => change({ url: "/api/punchdown" });

$("#punchdown-make").addEventListener("click", () => change({ url: "/api/punchdown/link", body: { origin: location.origin } }));
$("#punchdown-may-change").addEventListener("change", (e) => change({ url: "/api/punchdown/options", body: { may_change: e.target.checked } }));
$("#punchdown-copy").addEventListener("click", () => copyFrom(link));

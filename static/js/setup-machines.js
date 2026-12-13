/* The setup's first step: the machines that are asked what they run. */
import { $, $$, h, plural, randomHex, setChildren, setText } from "./dom.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

const LOCAL = "local";
const dialog = $("#dynamic-setup");
const form = $("#setup-connector");
const address = $("#setup-url");
let token = "";

// What to run on the other machine, with the token that is its alone. The image
// is fetched even if the machine has one: an older one may have no connector in it.
function command(how) {
  const image = dialog.dataset.image;
  if (how === "run") {
    return ["docker run -d --name tiles-connector --restart unless-stopped \\", "  --pull always --network host \\",
      "  -v /var/run/docker.sock:/var/run/docker.sock:ro \\", `  -e TILES_TOKEN=${token} \\`, `  ${image} python -m dynamic.connector`].join("\n");
  }
  return ["services:", "  tiles-connector:", `    image: ${image}`, "    pull_policy: always", "    container_name: tiles-connector", "    command: python -m dynamic.connector",
    "    network_mode: host", "    restart: unless-stopped", "    environment:", `      TILES_TOKEN: ${token}`, "    volumes:",
    "      - /var/run/docker.sock:/var/run/docker.sock:ro"].join("\n");
}

const drawCommand = () => setText($("#setup-command"), command($('input[name="setup-how"]:checked').value));

function showForm(on) {
  form.hidden = !on;
  $("#setup-another").hidden = on;
  if (!on) return;
  token = randomHex(24);
  address.value = "";
  setText($("#setup-connect-error"), "");
  drawCommand();
}

function row(machine) {
  // Where it is asked, for one that is asked over the network.
  const facts = [machine.id !== LOCAL && machine.url, plural(machine.count, "container"), machine.address && `opened at ${machine.address}`];
  const said = machine.ok === false
    ? h("span", { class: "error" }, machine.error)
    : h("span", { class: "note" }, facts.filter(Boolean).join(", "));
  return h("div", { class: "row", dataset: { machine: machine.id } }, h("div", {}, h("strong", {}, machine.name), said),
    h("button", { type: "button", class: "btn btn--small", onclick: () => send(`/api/dynamic/machines/${machine.id}`, { method: "DELETE" }) }, "Remove"));
}

function draw() {
  const hasLocal = data.machines.some((machine) => machine.id === LOCAL);
  setChildren($("#setup-machines"), data.machines.map(row));
  $("#setup-machines").hidden = !data.machines.length;
  $("#setup-local").hidden = hasLocal || !data.docker;
  $("#setup-no-docker").hidden = hasLocal || data.docker;
  const typed = $("#setup-local-address");
  if (!typed.value) typed.value = location.hostname;
}

// The first look at a machine takes a moment: each of its apps is called on.
function busy(button, label, on = true) {
  button.disabled = on;
  setText(button, label);
}

async function connect() {
  const button = $("#setup-connect");
  const error = $("#setup-connect-error");
  setText(error, "");
  busy(button, "Connecting");
  const done = await send("/api/dynamic/machines", { body: { url: address.value, token } }, (err) => setText(error, err.message));
  busy(button, "Connect", false);
  if (!done) return;
  showForm(false);
  toast("Connected. Its apps are on the dashboard.");
}

async function addLocal(e) {
  busy(e.target, "Looking at its apps");
  await send("/api/dynamic/machines", { body: { id: LOCAL, address: $("#setup-local-address").value.trim() } });
  busy(e.target, "Add this machine", false);
}

onData(draw);
$("#setup-another").addEventListener("click", () => showForm(true));
$("#setup-connect").addEventListener("click", connect);
$("#setup-local-add").addEventListener("click", addLocal);
address.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); connect(); } });
$$('input[name="setup-how"]').forEach((radio) => radio.addEventListener("change", drawCommand));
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

async function copy() {
  const command = $("#setup-command");
  const asked = navigator.clipboard && await navigator.clipboard.writeText(command.textContent).then(() => true, () => false);
  if (asked || copySelected(command)) toast("Copied");
  else toast("This browser won't copy it. It is selected: press Ctrl+C.", { error: true });
}
$("#setup-copy").addEventListener("click", copy);

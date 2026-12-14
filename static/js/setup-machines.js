/* The setup's first step: the machines that are asked what they run. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { data, onData, send } from "./setup-data.js";
import { toast } from "./toast.js";

const LOCAL = "local";
const PORT = 5599;   // the connector's, unless another is typed beside its address
const dialog = $("#dynamic-setup");
const form = $("#setup-connector");
const address = $("#setup-url");
const port = $("#setup-port");
const KEPT = "hg-connector-token";
let token = "";

// The token in the command stays the same until a machine has connected with it:
// the command may be running there already when this window is closed, or the
// page loaded again. It is kept for as long as the tab is.
function tokenNow() {
  try {
    token ||= sessionStorage.getItem(KEPT) || randomHex(24);
    sessionStorage.setItem(KEPT, token);
  } catch {
    token ||= randomHex(24);   // a private window may refuse to keep it
  }
  return token;
}
function tokenUsed() {
  token = "";
  try { sessionStorage.removeItem(KEPT); } catch { /* nothing was kept */ }
}

// The port typed beside the address, which the command is written with too.
function portNow() {
  const typed = Number(port.value);
  return Number.isInteger(typed) && typed > 0 && typed < 65536 ? typed : PORT;
}

// What to run on the other machine, with the token that is its alone. The image
// is fetched even if the machine has one: an older one may have no connector in it.
// A connector there already, stopped or not, is taken away first, so the same
// command can be run again with a new token.
// With it, the connector may also look around its machine's network.
const looks = () => $("#setup-discover").checked;

function command(how) {
  const image = dialog.dataset.image;
  if (how === "run") {
    return ["docker rm -f tiles-connector 2>/dev/null", "docker run -d --name tiles-connector --restart unless-stopped \\", "  --pull always --network host \\",
      "  -v /var/run/docker.sock:/var/run/docker.sock:ro \\", `  -e TILES_TOKEN=${token} \\`, `  -e TILES_CONNECTOR_PORT=${portNow()} \\`,
      ...(looks() ? ["  -e TILES_DISCOVER=1 \\"] : []), `  ${image} python -m dynamic.connector`].join("\n");
  }
  return ["services:", "  tiles-connector:", `    image: ${image}`, "    pull_policy: always", "    container_name: tiles-connector", "    command: python -m dynamic.connector",
    "    network_mode: host", "    restart: unless-stopped", "    environment:", `      TILES_TOKEN: ${token}`, `      TILES_CONNECTOR_PORT: "${portNow()}"`,
    ...(looks() ? ['      TILES_DISCOVER: "1"'] : []), "    volumes:", "      - /var/run/docker.sock:/var/run/docker.sock:ro"].join("\n");
}

const drawCommand = () => setText($("#setup-command"), command($('input[name="setup-how"]:checked').value));

function showForm(on) {
  form.hidden = !on;
  $("#setup-another").hidden = on;
  if (!on) return;
  tokenNow();
  address.value = "";
  port.value = PORT;
  setText($("#setup-connect-error"), "");
  drawCommand();
}

// Whether it looks around its network, and how that went.
function around(machine) {
  if (!machine.discover) return null;
  const went = machine.around;
  if (went && !went.ok) return h("span", { class: "error" }, went.error);
  return h("span", { class: "note" }, went ? `${plural(went.count, "device")} on its network` : "Looking around its network");
}

async function setLooks(machine, on, input) {
  input.disabled = true;
  if (!await send("/api/dynamic/machines", { body: { id: machine.id, discover: on } })) input.checked = !on;
  input.disabled = false;
}

function row(machine) {
  // Where it is asked, for one that is asked over the network.
  const facts = [machine.id !== LOCAL && machine.url, plural(machine.count, "container"), machine.address && `opened at ${machine.address}`];
  const said = machine.ok === false
    ? h("span", { class: "error" }, machine.error)
    : h("span", { class: "note" }, facts.filter(Boolean).join(", "));
  const looking = h("input", { type: "checkbox", role: "switch", checked: machine.discover, onchange: (e) => setLooks(machine, e.target.checked, e.target) });
  return h("div", { class: "row", dataset: { machine: machine.id } }, h("div", { class: "setup-machine" }, h("strong", {}, machine.name), said, around(machine)),
    h("label", { class: "switch switch--small", title: "Find the devices on its network" }, looking, h("span", {}, "Find devices")),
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

// The first look at a machine takes a moment, since each of its apps is called
// on: the button turns while it does, and can't be pressed twice.
function busy(button, label, on = true) {
  button.disabled = on;
  button.setAttribute("aria-busy", String(on));
  button.replaceChildren(...(on ? [svg("refresh", "spin")] : []), label);
}

async function connect() {
  const button = $("#setup-connect");
  const error = $("#setup-connect-error");
  setText(error, "");
  busy(button, "Connecting");
  const body = { url: address.value, port: portNow(), token, discover: looks() };
  const done = await send("/api/dynamic/machines", { body }, (err) => setText(error, err.message));
  busy(button, "Connect", false);
  if (!done) return;
  tokenUsed();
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
$("#setup-discover").addEventListener("change", drawCommand);
$("#setup-local-add").addEventListener("click", addLocal);
[address, port].forEach((field) => field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); connect(); } }));
port.addEventListener("input", drawCommand);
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

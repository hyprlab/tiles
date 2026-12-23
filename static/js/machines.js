/* Settings > Machines: the machines that are asked what they run, and the
 * connector that adds another. */
import { $, $$, h, plural, randomHex, setChildren, setText, svg } from "./dom.js";
import { data, onData, send } from "./found-data.js";
import { toast } from "./toast.js";

const LOCAL = "local";
const PORT = 5599;   // the connector's, unless another is typed beside its address
const form = $("#connector");
const address = $("#connector-url");
const port = $("#connector-port");
const KEPT = "hg-connector-token";
let token = "";

// The token in the command stays the same until a machine has connected with it:
// the command may be running there already when Settings is closed, or the page
// loaded again. It is kept for as long as the tab is.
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
const looks = () => $("#connector-discover").checked;

function command(how) {
  const image = form.dataset.image;
  if (how === "run") {
    return ["docker rm -f tiles-connector 2>/dev/null", "docker run -d --name tiles-connector --restart unless-stopped \\", "  --pull always --network host \\",
      "  -v /var/run/docker.sock:/var/run/docker.sock:ro \\", `  -e TILES_TOKEN=${token} \\`, `  -e TILES_CONNECTOR_PORT=${portNow()} \\`,
      ...(looks() ? ["  -e TILES_DISCOVER=1 \\"] : []), `  ${image} python -m dynamic.connector`].join("\n");
  }
  return ["services:", "  tiles-connector:", `    image: ${image}`, "    pull_policy: always", "    container_name: tiles-connector", "    command: python -m dynamic.connector",
    "    network_mode: host", "    restart: unless-stopped", "    environment:", `      TILES_TOKEN: ${token}`, `      TILES_CONNECTOR_PORT: "${portNow()}"`,
    ...(looks() ? ['      TILES_DISCOVER: "1"'] : []), "    volumes:", "      - /var/run/docker.sock:/var/run/docker.sock:ro"].join("\n");
}

const drawCommand = () => setText($("#connector-command"), command($('input[name="connector-how"]:checked').value));

function showForm(on) {
  form.hidden = !on;
  $("#machine-add").hidden = on;
  if (!on) return;
  tokenNow();
  address.value = "";
  port.value = PORT;
  setText($("#connector-error"), "");
  drawCommand();
}

// A connector from before they spoke HTTPS: what it says, and its token, cross
// the network as they are until it is started again with today's command.
function plain(machine) {
  if (machine.ok !== true || machine.encrypted !== false) return null;
  return h("span", { class: "note machine-plain" }, "Not encrypted. Add it again with the command from Add a machine to update its connector.");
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

// This machine was added at a name, which may lead to a proxy and not to its apps'
// ports: one press opens them at its own IP address.
function openByIp(machine) {
  if (machine.id !== LOCAL || !machine.ip || machine.address === machine.ip) return null;
  const use = () => send("/api/dynamic/machines", { body: { id: LOCAL, address: machine.ip } });
  return h("button", { type: "button", class: "note textlink", onclick: use }, `Open its apps at ${machine.ip}`);
}

function row(machine) {
  // Where it is asked, for one that is asked over the network.
  const named = machine.address !== machine.ip;
  const facts = [machine.id === LOCAL ? named && machine.ip : machine.url, plural(machine.count, "container"), machine.address && `opened at ${machine.address}`];
  const said = machine.ok === false
    ? h("span", { class: "error" }, machine.error)
    : h("span", { class: "note" }, facts.filter(Boolean).join(", "));
  const looking = h("input", { type: "checkbox", role: "switch", checked: machine.discover, onchange: (e) => setLooks(machine, e.target.checked, e.target) });
  return h("div", { class: "row", dataset: { machine: machine.id } }, h("div", { class: "machine-facts" }, h("strong", {}, machine.name), said, plain(machine), around(machine), openByIp(machine)),
    h("label", { class: "switch switch--small", title: "Find the devices on its network" }, looking, h("span", {}, "Find devices")),
    h("button", { type: "button", class: "btn btn--xs", onclick: () => send(`/api/dynamic/machines/${machine.id}`, { method: "DELETE" }) }, "Remove"));
}

function draw() {
  const hasLocal = data.machines.some((machine) => machine.id === LOCAL);
  setChildren($("#machine-rows"), data.machines.map(row));
  $("#machine-rows").hidden = !data.machines.length;
  $("#machine-local").hidden = hasLocal || !data.docker;
  $("#machine-no-docker").hidden = hasLocal || data.docker;
  const typed = $("#machine-local-address");
  // The page's own address may be a proxy's: this machine's is surer, when Tiles can see it.
  if (!typed.value) typed.value = data.ip || location.hostname;
}

// The first look at a machine takes a moment, since each of its apps is called
// on: the button turns while it does, and can't be pressed twice.
function busy(button, label, on = true) {
  button.disabled = on;
  button.setAttribute("aria-busy", String(on));
  button.replaceChildren(...(on ? [svg("refresh", "spin")] : []), label);
}

async function connect() {
  const button = $("#connector-connect");
  const error = $("#connector-error");
  setText(error, "");
  busy(button, "Connecting");
  const body = { url: address.value, port: portNow(), token, discover: looks() };
  const done = await send("/api/dynamic/machines", { body }, (err) => setText(error, err.message));
  busy(button, "Connect", false);
  if (!done) return;
  tokenUsed();
  showForm(false);
  toast("Connected. What it runs is in Found services, beside your services.");
}

async function addLocal(e) {
  busy(e.target, "Looking at its apps");
  await send("/api/dynamic/machines", { body: { id: LOCAL, address: $("#machine-local-address").value.trim() } });
  busy(e.target, "Add this machine", false);
}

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
  const shown = $("#connector-command");
  const asked = navigator.clipboard && await navigator.clipboard.writeText(shown.textContent).then(() => true, () => false);
  if (asked || copySelected(shown)) toast("Copied");
  else toast("This browser won't copy it. It is selected: press Ctrl+C.", { error: true });
}

onData(draw);
$("#machine-add").addEventListener("click", () => showForm(true));
$("#connector-connect").addEventListener("click", connect);
$("#connector-discover").addEventListener("change", drawCommand);
$("#machine-local-add").addEventListener("click", addLocal);
[address, port].forEach((field) => field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); connect(); } }));
port.addEventListener("input", drawCommand);
$$('input[name="connector-how"]').forEach((radio) => radio.addEventListener("change", drawCommand));
$("#connector-copy").addEventListener("click", copy);

/* Settings > Machines, with the machines (machines.js), and Settings >
 * Notifications: when to notify, and which other app and which email to send
 * them to. Both are drawn from what the server says of the machines; each choice
 * is kept at once. */
import { api } from "./api.js";
import { $, $$, plural, setText } from "./dom.js";
import { loadSetup, onData } from "./found-data.js";
import { model, setModel } from "./found.js";
import "./machines.js";
import { toastError } from "./toast.js";

const CHOICES = ["notify_format", "smtp_security"];
const SMTP = ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "smtp_from", "smtp_to"];
const TYPED = ["missing_minutes", "stopped_days", "unseen_hours", "quiet_days", "notify_url", ...SMTP];
// On or off; with each way of telling, what it needs shows only while it is on.
// follow: whether an entry that follows what it is changes services.yaml by itself.
const SWITCHES = { follow: null, notify_app: "#notify-app-more", notify_email: "#notify-email-more" };
const typed = (key) => $(`#dyn-set-${key}`);

function draw() {
  const { options, machines } = model;
  CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => { radio.checked = radio.value === options[key]; }));
  TYPED.forEach((key) => { if (document.activeElement !== typed(key)) typed(key).value = options[key] ?? ""; });
  // The mail server's password never comes back from the server; only whether it has one.
  typed("smtp_password").placeholder = options.smtp_password_set ? "Saved" : "";
  Object.entries(SWITCHES).forEach(([key, more]) => {
    typed(key).checked = !!options[key];
    if (more) $(more).hidden = !options[key];
  });
  const silent = machines.filter((each) => each.ok === false).length;
  const said = `${plural(machines.length, "machine")} connected${silent ? `, ${silent} not answering` : ""}`;
  setText($("#dyn-set-summary"), said);
}

const change = (body) => api("/api/dynamic/options", { body }).then(setModel).then(draw).catch((err) => { toastError(err); draw(); });

export function drawFoundSettings() {
  draw();
  loadSetup().catch(toastError);
}

onData(draw);
CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => radio.addEventListener("change", () => change({ [key]: radio.value }))));
// A password is kept as typed, spaces and all.
const valueOf = (key) => (key === "smtp_password" ? typed(key).value : typed(key).value.trim());
TYPED.forEach((key) => typed(key).addEventListener("change", () => change({ [key]: valueOf(key) })));
Object.keys(SWITCHES).forEach((key) => typed(key).addEventListener("change", (e) => change({ [key]: e.target.checked })));

// Whether email works, now, rather than at the next notification.
async function testEmail(e) {
  const button = e.currentTarget;
  const said = $("#dyn-set-test-said");
  button.disabled = true;
  setText(said, "Sending");
  said.classList.remove("is-error");
  try {
    await api("/api/dynamic/options/test-email", { method: "POST" });
    setText(said, "Sent. Check the inbox it went to.");
  } catch (err) {
    setText(said, err.message);
    said.classList.add("is-error");
  }
  button.disabled = false;
}
$("#dyn-set-test-email").addEventListener("click", testEmail);

/* Settings > Account: the profile and the password. The sidebar's name follows
 * what is saved. */
import { api } from "./api.js";
import { $, $$, setText } from "./dom.js";
import { toast } from "./toast.js";

const profile = $("#account-form");
const password = $("#password-form");
const PROFILE = ["name", "username", "email"];

const values = (form, names) => Object.fromEntries(names.map((n) => [n, form.elements[n].value.trim()]));
let saved = values(profile, PROFILE);

function say(form, message) {
  setText($(".error", form), message);
}

function busy(form, on) {
  const go = $(".account-go", form);
  go.disabled = on;
  go.setAttribute("aria-busy", String(on));
}

// Save is offered while something differs from what is saved.
function profileChanged() {
  const now = values(profile, PROFILE);
  $(".account-go", profile).disabled = PROFILE.every((n) => now[n] === saved[n]);
  say(profile, "");
}

// Change password is offered once all three are filled in.
function passwordChanged() {
  $(".account-go", password).disabled = $$("input.input", password).some((i) => !i.value);
  say(password, "");
}

function showSaved(account) {
  saved = { name: account.name, username: account.username, email: account.email };
  PROFILE.forEach((n) => { profile.elements[n].value = saved[n]; });
  password.elements.who.value = account.username;
  setText($("#account-avatar"), account.display_name[0].toUpperCase());
  setText($("#account-name"), account.display_name);
  setText($("#account-sub"), account.email || `@${account.username}`);
}

async function send(form, url, body, done) {
  busy(form, true);
  try {
    done(await api(url, { body }));
    busy(form, false);
    $(".account-go", form).disabled = true;
  } catch (err) {
    busy(form, false);
    if (!err.told) say(form, err.message);
  }
}

profile.addEventListener("input", profileChanged);
profile.addEventListener("submit", (e) => {
  e.preventDefault();
  send(profile, "/api/account", values(profile, PROFILE), showSaved);
});

password.addEventListener("input", passwordChanged);
password.addEventListener("submit", (e) => {
  e.preventDefault();
  const body = { current: password.elements.current.value, new: password.elements.new.value, confirm: password.elements.confirm.value };
  send(password, "/api/account/password", body, () => {
    $$("input.input", password).forEach((i) => { i.value = ""; });
    toast("Password changed.");
  });
});

// Each time the pane opens: what is saved, and no password left typed in.
export function drawAccount() {
  showSaved({ ...saved, display_name: saved.name || saved.username });
  $$("input.input", password).forEach((i) => { i.value = ""; });
  say(profile, "");
  say(password, "");
  $$(".account-go").forEach((b) => { b.disabled = true; });
}

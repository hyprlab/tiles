/* Settings > Dynamic: how much the Dynamic Dashboard does by itself, when it asks,
 * and where else it says so. Each choice is kept at once. */
import { api } from "./api.js";
import { $, $$, plural, setText } from "./dom.js";
import { loadDynamic, model, open, setModel } from "./dynamic.js";
import { toastError } from "./toast.js";

const CHOICES = ["additions", "changes", "notify_format", "detail", "ai_provider"];
const TYPED = ["missing_minutes", "stopped_days", "quiet_days", "notify_url", "ai_url", "ai_model"];
// What each model is reached at, and called, when nothing is typed.
const MODELS = {
  ollama: ["http://localhost:11434", "llama3.1"],
  openai: ["https://api.openai.com/v1", "gpt-4o-mini"],
  anthropic: ["", "claude-opus-5-5"],
};
const typed = (key) => $(`#dyn-set-${key}`);

function draw() {
  const { options, machines, ready } = model;
  CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => { radio.checked = radio.value === options[key]; }));
  TYPED.forEach((key) => { if (document.activeElement !== typed(key)) typed(key).value = options[key] ?? ""; });
  typed("links").checked = !!options.links;
  drawAi(options.ai_provider, model.advice || {});
  const silent = machines.filter((each) => each.ok === false).length;
  const said = `${plural(machines.length, "machine")} asked every minute${silent ? `, ${silent} not answering` : ""}.`;
  setText($("#dyn-set-summary"), ready ? said : "Not set up yet: the machines to ask, the sections, and where each app goes.");
}

function drawAi(provider, advice) {
  $("#dyn-ai").hidden = provider === "off";
  if (provider === "off") return;
  const [url, name] = MODELS[provider];
  typed("ai_url").placeholder = url;
  typed("ai_model").placeholder = name;
  $("#dyn-ai-url-field").hidden = provider === "anthropic";
  $("#dyn-ai-key-field").hidden = provider === "ollama";
  $("#dyn-ai-key").placeholder = advice.key ? "Kept. Type another to replace it" : "";
  const said = $("#dyn-ai-said");
  said.classList.toggle("error", !!advice.error);
  setText(said, advice.error || "Asked every ten minutes about what nothing else could place.");
}

const change = (body) => api("/api/dynamic/options", { body }).then(setModel).then(draw).catch((err) => { toastError(err); draw(); });

export function drawDynamicSettings() {
  draw();
  loadDynamic().then(draw).catch(toastError);
}

CHOICES.forEach((key) => $$(`input[name="${key}"]`).forEach((radio) => radio.addEventListener("change", () => change({ [key]: radio.value }))));
TYPED.forEach((key) => typed(key).addEventListener("change", () => change({ [key]: typed(key).value.trim() })));
typed("links").addEventListener("change", (e) => change({ links: e.target.checked }));
$("#dyn-ai-key").addEventListener("change", (e) => {
  api("/api/dynamic/ai-key", { body: { key: e.target.value.trim() } }).then(setModel).then(() => { e.target.value = ""; draw(); }).catch(toastError);
});
$("#dyn-set-open").addEventListener("click", () => { $("#settings").close(); open.setup(); });

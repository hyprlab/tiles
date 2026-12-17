/* Settings > Homepage: which services.yaml and bookmarks.yaml are edited, and
 * which container restarts. */
import { api } from "./api.js";
import { $, h, setText } from "./dom.js";
import { Finder } from "./finder.js";
import { restartHomepage } from "./restart.js";
import { saveAll } from "./save.js";
import { app, changed } from "./store.js";
import { toast, toastError } from "./toast.js";
import { ask } from "./windows.js";

const container = $("#container");
let finder = null;
let finding = null;   // which file is being looked for
let savedContainer = "";

// Each file, looked for in its own way (finder.js).
const FILES = {
  services: { url: "/api/connection/detect", asks: "Where is the services.yaml Homepage uses?", now: "services_path" },
  bookmarks: {
    url: "/api/connection/detect/bookmarks", file: { name: "bookmarks.yaml", field: "bookmarks_path", now: "bookmarks_path" },
    asks: "Homepage reads bookmarks.yaml from the same folder as services.yaml, so the one there is usually right.", now: "bookmarks_path",
  },
};

function fileRow(kind, label, { path, host, problem, note }) {
  return h("div", { class: "row" }, h("div", {}, h("strong", {}, label), h("span", { class: "path" }, path),
    host && host !== path && h("span", { class: "note" }, `On the host: ${host}`),
    note && h("span", { class: "note" }, note),
    problem && h("span", { class: "error" }, problem)),
  h("button", { type: "button", class: "btn btn--xs", id: `files-change-${kind}`, onclick: () => setFinding(kind) }, "Change"));
}

const trouble = (exists, writable) => (writable ? "" : exists ? "This container isn't allowed to write to it." : "This container can't create it.");

function draw(state) {
  const beside = state.bookmarks_path === state.bookmarks_beside;
  $("#files-now").replaceChildren(
    fileRow("services", "Services", { path: state.services_path, host: state.host_path, problem: trouble(state.exists, state.writable) }),
    fileRow("bookmarks", "Bookmarks", {
      path: state.bookmarks_path, host: state.bookmarks_host_path, problem: trouble(state.bookmarks_exists, state.bookmarks_writable),
      // Said only when it isn't where Homepage reads it.
      note: !beside && "Chosen here. Homepage only reads the bookmarks.yaml beside its services.yaml.",
    }));
  savedContainer = state.homepage_container || "";
  container.value = savedContainer;
  $("#container-save").disabled = true;
  setText($("#container-note"), state.docker_available ? "" : "Docker isn't connected");
  $("#restart").disabled = !state.docker_available;
}

export function drawHomepage() {
  setFinding(null);
  api("/api/connection").then(draw).catch(toastError);
}

// kind: the file to look for, or nothing to stop looking.
function setFinding(kind) {
  finding = kind;
  $("#files-finder").hidden = !kind;
  $("#files-now").hidden = !!kind;
  if (!kind) return;
  setText($("#files-finding"), FILES[kind].asks);
  finder = new Finder($("#finder"), FILES[kind].url, FILES[kind].file);
  finder.look();
}

// With no services.yaml where it should be, start by finding it.
export const findFile = () => setFinding("services");

async function useFile() {
  if (!await saveAll()) {
    const sure = await ask({ title: "Switch files?", text: "Some changes to the file you have open aren't saved, and will be lost.", action: "Switch", danger: true });
    if (!sure) return;
  }
  const state = await finder.use();
  if (!state) return;
  app.selected = null;
  await Promise.all(Object.values(app.docs).map((d) => d.load())).catch(toastError);
  changed("load");
  $("#settings-modal").close();
  toast(`Now editing ${state[FILES[finding].now]}`);
}

$("#files-cancel").addEventListener("click", () => setFinding(null));
$("#files-use").addEventListener("click", useFile);
$("#restart").addEventListener("click", async (e) => {
  e.target.disabled = true;
  await restartHomepage();
  e.target.disabled = false;
});
container.addEventListener("input", () => { $("#container-save").disabled = container.value.trim() === savedContainer; });
$("#container-save").addEventListener("click", () =>
  api("/api/connection", { body: { homepage_container: container.value.trim() } }).then(draw).catch(toastError));

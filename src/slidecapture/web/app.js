const STYLES = [
  ["inspora", "Inspora", "White archive, filter pills, captioned cards"],
  ["affectui", "affectUI", "Centered headline, pill pair, quiet facts"],
  ["horizonx", "HorizonX", "Black promo bar and an oversized headline"],
  ["landdding", "Landdding", "Warm gallery, search pill, and stat strip"],
  ["bencho", "Bencho", "Centered type, one black pill, soft gray cards"],
  ["sixtyfps", "60fps", "Giant wordmark, chips, and an iOS grouped list"],
  ["boardui", "BoardUI", "Dashboard rail, KPI cards, blue primary"],
  ["transitions", "Transitions", "Prompt card, chips, and motion on change"],
];

let lastStatus = "";
let lastCount = "";

function api() {
  return window.pywebview && window.pywebview.api;
}

function setText(name, value) {
  document.querySelectorAll(`[data-bind="${name}"]`).forEach((node) => {
    node.textContent = value;
  });
}

function apply(state) {
  document.body.dataset.style = state.style;
  document.querySelectorAll("section.style").forEach((section) => {
    section.hidden = section.dataset.style !== state.style;
  });
  setText("status", state.status);
  setText("detail", state.detail);
  setText("flow", state.flow);
  setText("target", state.target);
  setText("count", state.count);
  setText("slidesLabel", state.count === "1" ? "1 slide saved" : `${state.count} slides saved`);
  setText("action", state.action);
  setText("flowShort", state.flowShort);
  setText("targetShort", state.targetShort);
  document.querySelectorAll("[data-action='toggle']").forEach((button) => {
    button.textContent = state.actionLabel;
  });
  if (state.style === "transitions" && (state.status !== lastStatus || state.count !== lastCount)) {
    document.body.classList.remove("pulse");
    void document.body.offsetWidth;
    document.body.classList.add("pulse");
    window.setTimeout(() => document.body.classList.remove("pulse"), 220);
  }
  lastStatus = state.status;
  lastCount = state.count;
  const query = document.querySelector("[data-filter]");
  if (query && query.value) filterLand(query.value);
}

function filterLand(query) {
  const needle = query.trim().toLowerCase();
  document.querySelectorAll(".land-gallery article").forEach((card) => {
    card.hidden = needle !== "" && !card.textContent.toLowerCase().includes(needle);
  });
}

async function refresh() {
  const bridge = api();
  if (!bridge) return;
  apply(await bridge.snapshot());
}

function closeSheet() {
  document.getElementById("sheet").hidden = true;
}

function openSheet(title, body) {
  document.getElementById("sheet-title").textContent = title;
  document.getElementById("sheet-body").replaceChildren(body);
  document.getElementById("sheet").hidden = false;
}

function element(tag, options = {}) {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.text) node.textContent = options.text;
  if (options.id) node.id = options.id;
  if (options.type) node.type = options.type;
  return node;
}

function labeled(text, control) {
  const label = element("label", { text });
  label.append(control);
  return label;
}

async function openStyles() {
  const state = await api().snapshot();
  const body = element("div");
  STYLES.forEach(([id, title, principle]) => {
    const row = element("div", { className: "row" });
    const copy = element("div");
    copy.append(element("strong", { text: title }), element("div", { text: principle }));
    const button = element("button", { type: "button", text: id === state.style ? "Current" : "Use" });
    button.dataset.stylePick = id;
    row.append(copy, button);
    body.append(row);
  });
  openSheet("Styles", body);
}

async function openSessions() {
  const sessions = await api().sessions();
  const body = element("div");
  if (!sessions.length) {
    body.append(element("p", { text: "No capture sessions yet." }));
    openSheet("Sessions", body);
    return;
  }
  sessions.forEach((session) => {
    const row = element("div", { className: "row" });
    const copy = element("div");
    copy.append(
      element("strong", { text: session.title }),
      element("div", { text: `${session.started} · ${session.images} slides` }),
    );
    const button = element("button", { type: "button", text: "Open" });
    button.dataset.session = String(session.id);
    row.append(copy, button);
    body.append(row);
  });
  openSheet("Sessions", body);
}

async function openSettings() {
  const settings = await api().settings();
  const body = element("div");
  const mode = element("select", { id: "capture-mode" });
  [["monitor", "Monitor"], ["window", "Window title contains"]].forEach(([value, label]) => {
    const option = element("option", { text: label });
    option.value = value;
    option.selected = settings.capture_mode === value;
    mode.append(option);
  });
  const monitor = element("input", { id: "monitor", type: "number" });
  monitor.min = "1";
  monitor.value = String(settings.monitor);
  const windowTitle = element("input", { id: "window-title", type: "text" });
  windowTitle.value = settings.window_title || "";
  const poll = element("input", { id: "poll", type: "number" });
  poll.min = "2";
  poll.step = "0.5";
  poll.value = String(settings.poll_seconds);
  const paste = element("input", { id: "paste", type: "checkbox" });
  paste.checked = Boolean(settings.paste_to_flow);
  const keepalive = element("input", { id: "keepalive", type: "checkbox" });
  keepalive.checked = Boolean(settings.keepalive);
  const actions = element("div", { className: "actions" });
  const save = element("button", { id: "save-settings", type: "button", className: "primary", text: "Save" });
  const cancel = element("button", { id: "sheet-cancel", type: "button", text: "Cancel" });
  actions.append(save, cancel);
  body.append(
    element("label", { text: "Capture from" }),
    mode,
    element("label", { text: "Monitor number" }),
    monitor,
    element("label", { text: "Window title" }),
    windowTitle,
    element("label", { text: "Seconds between checks" }),
    poll,
    labeled(" Paste each new slide into the open Wispr Flow note", paste),
    labeled(" Also save an unchanged frame every 30 seconds", keepalive),
    actions,
  );
  openSheet("Settings", body);
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.id === "sheet-close" || button.id === "sheet-cancel") {
    closeSheet();
    return;
  }
  if (button.dataset.action === "toggle") {
    apply(await api().toggle());
    return;
  }
  if (button.dataset.action === "notes" || button.dataset.open === "notes") {
    await api().open_notes();
    return;
  }
  if (button.dataset.open === "styles") {
    await openStyles();
    return;
  }
  if (button.dataset.open === "sessions") {
    await openSessions();
    return;
  }
  if (button.dataset.open === "settings") {
    await openSettings();
    return;
  }
  if (button.dataset.stylePick) {
    apply(await api().set_style(button.dataset.stylePick));
    closeSheet();
    return;
  }
  if (button.dataset.session) {
    await api().open_session(Number(button.dataset.session));
    return;
  }
  if (button.id === "save-settings") {
    const payload = {
      capture_mode: document.getElementById("capture-mode").value,
      monitor: Number(document.getElementById("monitor").value),
      window_title: document.getElementById("window-title").value,
      poll_seconds: Number(document.getElementById("poll").value),
      paste_to_flow: document.getElementById("paste").checked,
      keepalive: document.getElementById("keepalive").checked,
    };
    apply(await api().save_settings(payload));
    closeSheet();
  }
});

document.addEventListener("input", (event) => {
  if (event.target.matches("[data-filter]")) filterLand(event.target.value);
});

window.addEventListener("pywebviewready", () => {
  refresh();
  window.setInterval(refresh, 700);
});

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

function openSheet(title, html) {
  document.getElementById("sheet-title").textContent = title;
  document.getElementById("sheet-body").innerHTML = html;
  document.getElementById("sheet").hidden = false;
}

async function openStyles() {
  const state = await api().snapshot();
  const rows = STYLES.map(([id, title, principle]) => (
    `<div class="row"><div><strong>${title}</strong><div>${principle}</div></div><button type="button" data-style-pick="${id}">${id === state.style ? "Current" : "Use"}</button></div>`
  )).join("");
  openSheet("Styles", rows);
}

async function openSessions() {
  const sessions = await api().sessions();
  if (!sessions.length) {
    openSheet("Sessions", "<p>No capture sessions yet.</p>");
    return;
  }
  const rows = sessions.map((session) => (
    `<div class="row"><div><strong>${session.title}</strong><div>${session.started} · ${session.images} slides</div></div><button type="button" data-session="${session.id}">Open</button></div>`
  )).join("");
  openSheet("Sessions", rows);
}

async function openSettings() {
  const settings = await api().settings();
  openSheet("Settings", `
    <label>Capture from</label>
    <select id="capture-mode">
      <option value="monitor"${settings.capture_mode === "monitor" ? " selected" : ""}>Monitor</option>
      <option value="window"${settings.capture_mode === "window" ? " selected" : ""}>Window title contains</option>
    </select>
    <label>Monitor number</label>
    <input id="monitor" type="number" min="1" value="${settings.monitor}">
    <label>Window title</label>
    <input id="window-title" type="text" value="${settings.window_title || ""}">
    <label>Seconds between checks</label>
    <input id="poll" type="number" min="2" step="0.5" value="${settings.poll_seconds}">
    <label><input id="paste" type="checkbox"${settings.paste_to_flow ? " checked" : ""}> Paste each new slide into the open Wispr Flow note</label>
    <label><input id="keepalive" type="checkbox"${settings.keepalive ? " checked" : ""}> Also save an unchanged frame every 30 seconds</label>
    <div class="actions">
      <button type="button" class="primary" id="save-settings">Save</button>
      <button type="button" id="sheet-cancel">Cancel</button>
    </div>
  `);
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

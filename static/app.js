// app.js — front-end controller for the Guild Glory CDX web version.
// Talks to the REST API at /api/* and updates the UI.

const API = "";

// ---- helpers ----
async function api(method, path, body) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  const r = await fetch(API + path, opts);
  const data = await r.json();
  if (!r.ok) { alert("Error: " + JSON.stringify(data)); throw data; }
  return data;
}

function setBadge(el, on, text) {
  el.textContent = text;
  el.className = "badge " + (on ? "on" : "off");
}

// ---- tabs ----
document.querySelectorAll(".tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
    // refresh on tab open
    const t = btn.dataset.tab;
    if (t === "overview") refreshAll();
    if (t === "license") loadLicense();
    if (t === "accounts") loadAccounts();
    if (t === "matches") loadMatches();
    if (t === "guestgen") loadGuestGen();
    if (t === "proxies") loadProxies();
    if (t === "settings") loadSettings();
    if (t === "console") loadLogs();
  });
});

// ---- overview ----
async function refreshAll() {
  try {
    const s = await api("GET", "/api/status");
    document.getElementById("ov-licensed").textContent = s.licensed ? "Licensed" : "Not licensed";
    document.getElementById("ov-accounts").textContent = s.accounts;
    document.getElementById("ov-matches").textContent = s.matches.running ? "Running" : "Stopped";
    document.getElementById("ov-guestgen").textContent = s.guest_gen.running ? "Running" : "Stopped";
    document.getElementById("ov-proxies").textContent = s.proxies;
    document.getElementById("ov-backend").textContent = s.backend;
    setBadge(document.getElementById("status-badge"), s.licensed, s.licensed ? "Licensed" : "Unlicensed");
    document.getElementById("backend-info").textContent = s.backend + (s.device_connected ? " + device" : "");
  } catch (e) { console.error(e); }
}

// ---- license ----
async function loadLicense() {
  const d = await api("GET", "/api/license");
  setBadge(document.getElementById("lic-status"), d.licensed, d.licensed ? "Licensed" : "Not licensed");
  document.getElementById("lic-key").textContent = d.key_code;
}
async function activateLicense() {
  const key = document.getElementById("lic-key-input").value;
  const d = await api("POST", "/api/license/activate", { key, device: "web" });
  setBadge(document.getElementById("lic-status"), d.licensed, d.licensed ? "Licensed" : "Not licensed");
  document.getElementById("lic-key").textContent = d.key_code;
}
async function verifyCredit() {
  const name = document.getElementById("lic-verify-input").value;
  const d = await api("POST", "/api/license/verify", { name });
  alert("Credit verified: " + d.verified);
}

// ---- accounts ----
async function loadAccounts() {
  const d = await api("GET", "/api/status");
  document.getElementById("acc-status").textContent = d.accounts > 0 ? "Loaded" : "Empty";
  document.getElementById("acc-count").textContent = d.accounts;
  // load full account list from state via console snapshot
  const snap = await api("GET", "/api/console/snapshot");
  // snapshot doesn't include raw accounts; show count. To show raw, we'd need a dedicated endpoint.
}
async function saveAccounts() {
  const raw = document.getElementById("acc-json").value.trim();
  if (!raw) return alert("Enter accounts JSON");
  let accounts;
  try { accounts = JSON.parse(raw); }
  catch { return alert("Invalid JSON"); }
  const d = await api("POST", "/api/accounts/set", { accounts });
  document.getElementById("acc-count").textContent = d.count;
  alert("Saved " + d.count + " accounts");
}
async function deleteAccounts() {
  const filt = document.getElementById("acc-filter").value;
  const d = await api("POST", "/api/accounts/delete", { filter: filt, count: 0 });
  alert("Removed " + d.removed + " accounts");
  loadAccounts();
}

// ---- matches ----
async function loadMatches() {
  const s = await api("GET", "/api/status");
  setBadge(document.getElementById("m-status"), s.matches.running, s.matches.running ? "Running" : "Stopped");
}
async function startMatches() {
  const d = await api("POST", "/api/matches/start", {
    squad: document.getElementById("m-squad").value,
    count: parseInt(document.getElementById("m-count").value),
    mode: document.getElementById("m-mode").value
  });
  alert("Matches started: " + d.count);
  loadMatches();
}
async function stopMatches() {
  await api("POST", "/api/matches/stop", { count: 0, force: true });
  loadMatches();
}

// ---- guest gen ----
async function loadGuestGen() {
  const s = await api("GET", "/api/status");
  setBadge(document.getElementById("g-status"), s.guest_gen.running, s.guest_gen.running ? "Running" : "Stopped");
}
async function startGuestGen() {
  const d = await api("POST", "/api/guestgen/start", {
    mode: "auto",
    rounds: parseInt(document.getElementById("g-rounds").value),
    pool: document.getElementById("g-pool").value,
    prefix: document.getElementById("g-prefix").value,
    unlimited: false,
    squad: "",
    proxy: document.getElementById("g-proxy").value,
    count: parseInt(document.getElementById("g-count").value),
    wait: false
  });
  alert("Guest gen started: " + document.getElementById("g-prefix").value);
  loadGuestGen();
}
async function stopGuestGen() {
  await api("POST", "/api/guestgen/stop", {});
  loadGuestGen();
}

// ---- proxies ----
async function loadProxies() {
  const s = await api("GET", "/api/status");
  document.getElementById("p-count").textContent = s.proxies;
}
async function saveProxies() {
  const raw = document.getElementById("p-json").value.trim();
  if (!raw) return alert("Enter proxies JSON");
  let proxies;
  try { proxies = JSON.parse(raw); }
  catch { return alert("Invalid JSON"); }
  const d = await api("POST", "/api/proxies/save", { proxies });
  document.getElementById("p-count").textContent = d.count;
  alert("Saved " + d.count + " proxies");
}
async function testProxies() {
  const d = await api("POST", "/api/proxies/test", {});
  alert(d.ok ? "Proxies tested" : "Test failed");
}

// ---- settings ----
async function loadSettings() {
  const snap = await api("GET", "/api/console/snapshot");
  // settings are in snapshot; load via status
  const s = await api("GET", "/api/status");
  document.getElementById("s-json").value = JSON.stringify(s.settings, null, 2);
}
async function saveSettings() {
  const raw = document.getElementById("s-json").value.trim();
  let settings;
  try { settings = JSON.parse(raw); }
  catch { return alert("Invalid JSON"); }
  await api("POST", "/api/settings/update", settings);
  alert("Settings updated");
}

// ---- console ----
async function loadLogs() {
  const d = await api("GET", "/api/console/logs");
  document.getElementById("console-output").textContent = d.logs.join("\n") || "(no logs)";
}
async function clearConsole() {
  await api("POST", "/api/console/clear", {});
  document.getElementById("console-output").textContent = "";
}
async function loadSnapshot() {
  const d = await api("GET", "/api/console/snapshot");
  document.getElementById("console-output").textContent = JSON.stringify(d.snapshot, null, 2);
}

// ---- init ----
refreshAll();
loadLicense();

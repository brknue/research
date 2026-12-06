// Launcher page (rule TOOL-LAUNCH-01): sends the values typed here to the local launcher, which runs a fixed list of
// commands. Nothing typed is executed as code; the launcher validates every value again.
"use strict";

const token = document.querySelector('meta[name="launcher-token"]').content;
const $ = id => document.getElementById(id);
const out = $("out");
let since = 0;

async function api(path, body) {
  const opt = body === undefined ? { headers: { "X-Launcher-Token": token } }
    : { method: "POST", headers: { "X-Launcher-Token": token, "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const d = await r.json();
  if (!r.ok || d.ok === false) throw new Error(d.error || `HTTP ${r.status}`);
  return d;
}

function showError(msg) { const e = $("error"); e.textContent = msg || ""; e.hidden = !msg; }

function values(form) {
  const p = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    p[el.name] = el.type === "checkbox" ? el.checked : el.value.trim();
  }
  return p;
}

// Show the origins fields only when the box is ticked.
document.querySelectorAll("form").forEach(f => {
  const box = f.querySelector('input[name="from_origins"]');
  if (!box) return;
  const sync = () => f.querySelectorAll(".origins, .origins-inline").forEach(x => x.hidden = !box.checked);
  box.addEventListener("change", sync); sync();
});

document.querySelectorAll("form.cmd").forEach(f => f.addEventListener("submit", async ev => {
  ev.preventDefault(); showError("");
  try { await api("/api/start", { action: f.dataset.action, params: values(f) }); out.focus({ preventScroll: true }); }
  catch (e) { showError(e.message); }
  poll();
}));

$("f-obs").addEventListener("submit", async ev => {
  ev.preventDefault(); showError("");
  try { await api("/api/observatory/start", { params: values($("f-obs")) }); }
  catch (e) { showError(e.message); }
  poll();
});
$("obs-open").addEventListener("click", async () => { showError(""); try { await api("/api/observatory/open", {}); } catch (e) { showError(e.message); } });
$("obs-stop").addEventListener("click", async () => { showError(""); try { await api("/api/observatory/stop", {}); } catch (e) { showError(e.message); } poll(); });
$("task-stop").addEventListener("click", async () => { try { await api("/api/stop", {}); } catch (e) { showError(e.message); } poll(); });
$("clear").addEventListener("click", () => { out.replaceChildren(); });
$("quit").addEventListener("click", async () => {
  if (!confirm("Quit the launcher? A running observatory is stopped and saved first.")) return;
  try { await api("/api/observatory/stop", {}); await api("/api/quit", {}); } catch (e) { /* already gone */ }
  document.body.replaceChildren(Object.assign(document.createElement("p"), { textContent: "The launcher has stopped. You can close this tab." }));
  clearInterval(timer);
});

function addLines(lines) {
  const atEnd = out.scrollTop + out.clientHeight >= out.scrollHeight - 30;
  const frag = document.createDocumentFragment();
  for (const l of lines) {
    const s = document.createElement("span");
    s.className = l.text.startsWith("$ ") ? "cmdline" : l.text.startsWith("[launcher]") ? "launcher" : l.src === "observatory" ? "observatory" : "";
    s.textContent = l.text + "\n";
    frag.appendChild(s);
  }
  out.appendChild(frag);
  while (out.childNodes.length > 4000) out.removeChild(out.firstChild);
  if (atEnd) out.scrollTop = out.scrollHeight;
}

async function poll() {
  let s;
  try { s = await api(`/api/state?since=${since}`); } catch (e) { $("task-status").textContent = "The launcher is not answering."; return; }
  addLines(s.lines); since = s.next;
  const t = s.task, o = s.observatory;
  const ts = $("task-status");
  ts.textContent = !t ? "No command running." : t.running ? `Running: ${t.cmd} (${t.seconds} s)` :
    `Finished: ${t.cmd} — ${t.exit === 0 ? "succeeded" : "exit code " + t.exit}`;
  ts.className = "status" + (t && t.running ? " running" : "");
  document.querySelectorAll("form.cmd button[type=submit]").forEach(b => b.disabled = !!(t && t.running));
  $("task-stop").disabled = !(t && t.running);
  const running = !!(o && o.running);
  const os_ = $("obs-status");
  os_.textContent = running ? (o.url ? `Running run '${o.run}' at ${o.url.split("#")[0]}` : `Starting run '${o.run}'…`)
    : o ? `Stopped${o.exit === 0 ? " and saved" : o.exit != null ? ` (exit code ${o.exit})` : ""}.` : "Not running.";
  os_.className = "status" + (running ? " running" : "");
  $("obs-start").disabled = running; $("obs-stop").disabled = !running; $("obs-open").disabled = !(running && o.url);
  $("obs-start").textContent = s.browser === "firefox" && s.firefox ? "Start and open in Firefox" : "Start and open in the browser";
  const dl = $("runs"); dl.replaceChildren(...s.runs.map(n => Object.assign(document.createElement("option"), { value: n })));
  $("runlist").textContent = s.runs.length ? s.runs.join(", ") : "none yet";
}

const timer = setInterval(poll, 700);
poll();

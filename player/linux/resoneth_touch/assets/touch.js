"use strict";
const $ = id => document.getElementById(id);
const buttons = [...document.querySelectorAll("[data-action]")];
const seek = $("seek"), dialog = $("confirm"), art = $("art");
const play = document.querySelector('[data-action="play"]');
const seconds = n => Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
const label = {play: "Přehrává se", pause: "Pozastaveno", stop: "Zastaveno"};
let current, ready = false, busy = false, drag, pending, timer, generation = 0;
let coverId, stamp = 0, messageTimer;

function feedback(text, warn = false) {
  clearTimeout(messageTimer);
  $("feedback").textContent = text;
  $("feedback").classList.toggle("warn", warn);
  if (!busy) messageTimer = setTimeout(() => { $("feedback").textContent = ""; }, 4500);
}

function controls() {
  const active = ready;
  for (const button of buttons) {
    const action = button.dataset.action;
    button.disabled = !active || (action !== "random" && !current.track)
      || (action === "prev" && current.cursor === 0)
      || (action === "next" && current.cursor + 1 >= current.total)
      || (action === "stop" && current.state === "stop")
      || (action === "shuffle" && current.total < 2);
  }
  seek.disabled = !active || !current.track || current.state === "stop" || current.duration <= 1;
  seek.setAttribute("aria-disabled", String(seek.disabled));
}

function progress() {
  if (drag || !current) return;
  const delta = ready && current.state === "play" ? (performance.now() - stamp) / 1000 : 0;
  const elapsed = current.state === "stop" ? 0 : current.elapsed + delta;
  seek.max = Math.max(0, Math.ceil(current.duration) - 1);
  showSeek(Math.floor(elapsed));
  $("elapsed").textContent = seconds(Math.min(current.duration || elapsed, elapsed));
}

function same(a, b) {
  return a && b && a.entry_id === b.entry_id && a.revision === b.revision && a.state === b.state;
}

function sourceFormat(t) {
  const rate = t.sample_rate || 0;
  const channels = t.channels === 2 ? "Stereo" : t.channels === 1 ? "Mono" : t.channels ? t.channels + " kanálů" : "";
  if (["DSF","DFF","DSD"].includes((t.codec || "").toUpperCase()))
    return [rate ? "DSD" + Math.round(rate / 44100) : "DSD", rate && (rate / 1e6).toLocaleString("cs-CZ", {maximumFractionDigits:4}) + " MHz", channels].filter(Boolean).join(" · ");
  return [t.codec, t.bits && t.bits + " bit", rate && (rate / 1000).toLocaleString("cs-CZ") + " kHz", channels].filter(Boolean).join(" · ");
}
function render(state, reason) {
  ready = Boolean(state?.ready);
  if (pending && (!ready || !same(pending, state))) dialog.close();
  if (drag && (!ready || !same(drag, state))) cancelSeek();
  $("connection").classList.toggle("warn", !ready);
  if (!ready) {
    $("connection").textContent = reason || (state?.online ? "Čekám na synchronizaci" : "Přehrávač offline");
    if (current) { current = {...current, elapsed: Number(seek.value)}; stamp = performance.now(); }
    $("status").textContent = current ? "Poslední známý stav" : "Čekám na připojení";
    controls();
    return;
  }
  if (!same(current, state) || current.elapsed !== state.elapsed) stamp = performance.now();
  current = state;
  const t = state.track;
  $("connection").textContent = t ? (state.cursor + 1) + "/" + state.total : "Připojeno";
  $("track").textContent = t ? t.title : "Prázdná fronta";
  for (const key of ["artist", "album", "genre"]) $(key).textContent = t?.[key] || "";
  $("format").textContent = t ? sourceFormat(t) : "";
  $("status").textContent = t ? label[state.state] : "Vyber skladby v Resoneth nebo použij náhodný výběr.";
  if (coverId !== t?.id) {
    coverId = t?.id;
    art.hidden = true;
    if (coverId) art.src = "/cover/" + encodeURIComponent(coverId);
    else art.removeAttribute("src");
  }
  const playing = state.state === "play";
  play.querySelectorAll("svg").forEach((icon, i) => icon.toggleAttribute("hidden", i !== Number(playing)));
  play.setAttribute("aria-label", playing ? "Pozastavit" : "Přehrát");
  for (const b of buttons) {
    const key = b.dataset.action;
    if (key === "shuffle") b.setAttribute("aria-pressed", String(state.mode === "random"));
    if (key === "like" || key === "dislike")
      b.setAttribute("aria-pressed", String(t?.preference === (key === "like" ? 1 : -1)));
  }
  $("duration").textContent = seconds(state.duration);
  progress();
  controls();
}

art.onload = () => { art.hidden = false; };
art.onerror = () => { art.hidden = true; };

async function request(path, options, timeout) {
  const controller = new AbortController();
  const limit = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch(path, {...options, signal: controller.signal, cache: "no-store"});
    if (!response.ok) throw response.status;
    return await response.json();
  } finally { clearTimeout(limit); }
}

async function poll() {
  const id = ++generation;
  try {
    const result = await request("/state", {}, 4500);
    if (id === generation) render(result);
  } catch (error) {
    if (id === generation) render(null, error === 404 ? "Aktualizuj Core" : "Core offline");
  } finally {
    if (id === generation) timer = setTimeout(poll, ready ? 1500 : 3000);
  }
}

async function send(action, expected, extra = {}) {
  if (busy || !ready || !same(expected, current)) return;
  busy = true;
  generation++;
  clearTimeout(timer);
  controls();
  feedback("");
  const {revision, entry_id, state} = expected;
  let error;
  try {
    await request("/command", {method:"POST", headers:{"Content-Type":"application/json","X-Resoneth":"1"},
      body: JSON.stringify({action, revision, entry_id, state, ...extra})}, 35000);
  } catch (e) { error = e; }
  await poll();
  busy = false;
  controls();
  if (error) feedback(error === 409 ? "Stav se změnil. Zkontroluj frontu." :
    error === 422 ? "Akci nelze provést." : "Výsledek nejistý. Ověř stav.", true);
  else feedback("");
}

for (const b of buttons) b.addEventListener("click", () => {
  if (!ready || busy || b.disabled) return;
  let action = b.dataset.action;
  if (action === "random") {
    pending = current;
    dialog.showModal();
    return;
  }
  if (action === "prev") action = "previous";
  if (action === "play" && current.state === "play") action = "pause";
  if (b.getAttribute("aria-pressed") === "true") action = action === "shuffle" ? "sequential" : "neutral";
  send(action, current);
});
dialog.onclose = () => { pending = null; };
$("cancel").onclick = () => dialog.close();
$("replace").onclick = () => {
  const expected = pending;
  dialog.close();
  send("random", expected, {confirm:true});
};

// Explicit pointer gesture; no native range input/change ordering.
let pointerId = null, requestedPosition;
function showSeek(value) {
  seek.value = Math.max(0, Math.min(Number(seek.max) || 0, value));
  seek.setAttribute("aria-valuemax", String(seek.max || 0));
  seek.setAttribute("aria-valuenow", String(seek.value));
  seek.querySelector("progress").max = Math.max(1, Number(seek.max) || 0);
  seek.querySelector("progress").value = seek.value;
}
function previewSeek(event) {
  const rect = seek.getBoundingClientRect();
  requestedPosition = Math.round(Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)) * seek.max);
  showSeek(requestedPosition);
  $("elapsed").textContent = seconds(requestedPosition);
}
function cancelSeek() {
  const id = pointerId;
  pointerId = null;
  drag = null;
  requestedPosition = undefined;
  if (id !== null && seek.hasPointerCapture(id)) seek.releasePointerCapture(id);
}
seek.onpointerdown = event => {
  if (busy || seek.disabled || pointerId !== null || !event.isPrimary || event.button !== 0) return;
  event.preventDefault();
  drag = current;
  pointerId = event.pointerId;
  seek.setPointerCapture(pointerId);
  previewSeek(event);
};
seek.onpointermove = event => {
  if (event.pointerId === pointerId && drag) previewSeek(event);
};
seek.onpointerup = event => {
  if (event.pointerId !== pointerId || !drag) return;
  previewSeek(event);
  const expected = drag, position = requestedPosition;
  cancelSeek();
  send("seek", expected, {position});
};
seek.onpointercancel = seek.onlostpointercapture = event => {
  if (event.pointerId === pointerId) { cancelSeek(); progress(); }
};
seek.onkeydown = event => {
  if (busy || seek.disabled || drag || !["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
  event.preventDefault();
  const position = event.key === "Home" ? 0 : event.key === "End" ? seek.max :
    Math.max(0, Math.min(seek.max, Number(seek.value) + (event.key === "ArrowRight" ? 5 : -5)));
  send("seek", current, {position});
};
setInterval(progress, 500);
controls();
poll();

// The wake gesture lands on a full-screen button, never on a transport control.
const powerDialog = $("power-dialog");
let powerBusy = false;
$("power-menu").onclick = () => { $("power-error").textContent = ""; powerDialog.showModal(); };
$("power-cancel").onclick = () => { if (!powerBusy) powerDialog.close(); };
powerDialog.addEventListener("cancel", e => { if (powerBusy) e.preventDefault(); });
async function power(action) {
  if (powerBusy) return;
  powerBusy = true;
  powerDialog.querySelectorAll("button").forEach(b => b.disabled = true);
  try {
    await request("/power", {method:"POST", headers:{"Content-Type":"application/json","X-Resoneth":"1"}, body:JSON.stringify({action})}, 8000);
    $("power-error").textContent = action === "reboot" ? "Restartování…" : "Vypínání…";
  } catch {
    $("power-error").textContent = "Výsledek nejistý. Ověř stav zařízení.";
    powerBusy = false;
    powerDialog.querySelectorAll("button").forEach(b => b.disabled = false);
  }
}
$("power-off").onclick = () => power("poweroff");
$("power-reboot").onclick = () => power("reboot");
const ambient = $("ambient"), photo = $("photo");
const playerScene = document.querySelector("main");
let idleSince = performance.now(), options, slide;
function wake() {
  idleSince = performance.now();
  if (!ambient.hidden) {
    ambient.hidden = true;
    // Present an opaque viewport before rebuilding the player scene.
    document.body.classList.add("ambient-repaint");
    requestAnimationFrame(() => requestAnimationFrame(() => {
      playerScene.hidden = false;
      document.body.classList.remove("ambient-repaint");
    }));
  }
}
document.addEventListener("pointerdown", () => { idleSince = performance.now(); }, true);
ambient.onclick = wake;
function clock() {
  const now = new Date();
  const time = now.toLocaleTimeString("cs-CZ", {hour:"2-digit",minute:"2-digit",hour12:false});
  if ($("player-clock").textContent !== time) $("player-clock").textContent = time;
  if (!ambient.hidden) {
    if ($("clock").textContent !== time) $("clock").textContent = time;
    const date = now.toLocaleDateString("cs-CZ", {weekday:"long",day:"numeric",month:"long",year:"numeric"});
    if ($("date").textContent !== date) $("date").textContent = date;
  }
}
function checkIdle() {
  if (!options?.enabled || busy || drag || dialog.open || powerDialog.open || (!options.while_playing && ready && current.state === "play")) {
    wake();
    return;
  }
  if (ambient.hidden && performance.now() - idleSince >= options.idle * 1000) {
    playerScene.hidden = true;
    ambient.hidden = false;
    clock();
  }
  
}
async function slides() {
  try {
    const data = await request("/ambient", {}, 12000);
    options = data.options;
    const item = data.photo;
    if (item?.id !== slide || (item && photo.hidden)) {
      slide = item?.id;
      photo.hidden = true;
      $("caption").textContent = "";
      if (item) {
        photo.onload = () => {
          photo.hidden = false;
          $("caption").textContent = item.title || "";
        };
        photo.src = "/photo/" + slide;
      } else photo.removeAttribute("src");
    }
    checkIdle();
  } catch { /* Keep the last good local slide during outages. */ }
  finally { setTimeout(slides, options?.enabled && !slide ? 15000 : 30000); }
}
clock();
setInterval(clock, 1000);
setInterval(checkIdle, 1000);
slides();

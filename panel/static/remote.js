"use strict";
// The phone remote (http://control.local): channels, volume, power. Nothing else.

const $ = (id) => document.getElementById(id);
let channels = [];
let pin = "";
let power = null;
let playing = null;
let role = null;        // "parent" | "kids" | "open"
let previous = null;    // the channel before the current one
let typed = "";

async function api(path, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  if (opts.json !== undefined) {
    opts.method = opts.method || "POST";
    opts.headers = { "Content-Type": "application/json" };
    opts.body = JSON.stringify(opts.json);
    delete opts.json;
  }
  const resp = await fetch(path, opts);
  let data = {};
  try { data = await resp.json(); } catch (_) { /* empty */ }
  if (resp.status === 401 && path !== "/api/login") showLogin();
  if (!resp.ok) throw new Error(data.detail || `Error ${resp.status}`);
  return data;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
}

function ic(name) {
  const i = document.createElement("i");
  i.className = `ic ic-${name}`;
  i.setAttribute("aria-hidden", "true");
  return i;
}

function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => { t.hidden = true; }, 2500);
}

const buzz = () => { if (navigator.vibrate) navigator.vibrate(25); };
const logoOf = (c) => `/api/channels/${encodeURIComponent(c.name)}/logo?v=${c.custom_logo ? "c" : "d"}`;

// ---------- PIN ----------

function showLogin() {
  $("remote").hidden = true;
  $("login").hidden = false;
  pin = "";
  drawDots();
}

function drawDots() {
  $("dots").replaceChildren(...Array.from({ length: Math.max(4, pin.length) }, (_, i) => el("span", { class: i < pin.length ? "on" : "" })));
}

function press(k) {
  $("login-error").textContent = "";
  if (k === "⌫") pin = pin.slice(0, -1);
  else if (k === "OK") { login(); return; }
  else if (pin.length < 8) pin += k;
  drawDots();
}

async function login() {
  try {
    const r = await api("/api/remote-login", { json: { pin } });
    role = r.role;
    start();
  } catch (e) {
    $("login-error").textContent = e.message;
  }
  pin = "";
  drawDots();
}

// ---------- remote ----------

async function send(action, channel) {
  buzz();
  const qs = channel !== undefined ? `?channel=${channel}` : "";
  try {
    const r = await api(`/api/remote/${action}${qs}`, { method: "POST" });
    if (r && r.message) toast(r.message);
    setTimeout(refresh, 700);
  } catch (e) { toast(e.message); }
}

async function digit(d) {
  buzz();
  try { await api(`/api/remote/digit/${d}`, { method: "POST" }); setTimeout(refresh, 800); } catch (e) { toast(e.message); }
}

function drawChannels() {
  $("channels").replaceChildren(...channels.map((c) => el("button", {
    class: "ch-btn" + (c.number === playing ? " on" : ""), onclick: () => send("channel", c.number),
  }, c.guide ? el("span", { class: "gicon" }, ic("list")) : el("img", { src: logoOf(c), alt: "", loading: "lazy" }),
  el("span", {}, el("span", { class: "n" }, String(c.number)), el("span", { class: "t" }, c.long_name)))));
}

async function refresh() {
  try {
    const s = await api("/api/status");
    power = s.power || { state: "on" };
    const p = s.player || {};
    const tvOn = power.state === "on";
    $("power").classList.toggle("off", !tvOn);
    $("power").setAttribute("aria-label", tvOn ? "Apagar la tele" : "Encender la tele");
    $("pinpad").hidden = !(s.online && tvOn && p.awaiting_pin);
    const ch = channels.find((c) => c.number === p.channel_number);
    const now = tvOn && s.online ? p.channel_number : null;
    if (now !== playing) {
      if (playing !== null && now !== null) previous = playing;
      playing = now;
      drawChannels();
    }
    const t = power.timer;
    $("timer-cancel").hidden = !t;
    $("timer-line").textContent = t ? `La tele se apaga a las ${t.slice(11, 16)}.` : "";
    if (!tvOn) {
      $("now-logo").hidden = true;
      $("now-ch").textContent = power.state === "setup" ? "Falta configurar el WiFi" : "La tele está durmiendo";
      $("now-title").textContent = power.state === "setup" ? "Hazlo desde el computador: trexbites.local" : "Toca el botón de encendido";
    } else if (!s.online) {
      $("now-logo").hidden = true;
      $("now-ch").textContent = "La tele está reiniciándose…";
      $("now-title").textContent = "";
    } else {
      $("now-logo").hidden = !ch || !!ch.guide;
      if (ch && !ch.guide) $("now-logo").src = logoOf(ch);
      $("now-ch").replaceChildren("Canal ", el("b", {}, String(p.channel_number ?? "?")), ` · ${ch ? ch.long_name : (p.network_name || "")}`);
      $("now-title").textContent = p.title ? `Ahora: ${p.title}` : "";
    }
  } catch (_) {
    $("now-ch").textContent = "No encuentro la tele…";
    $("now-title").textContent = "";
  }
}

async function loadNowNext() {
  try {
    const r = await api("/api/now-next");
    $("nownext").replaceChildren(...r.channels.map((c) => el("div", { class: "nn" },
      el("span", { class: "n" }, String(c.number)),
      el("span", { class: "t" }, el("b", {}, c.long_name),
        el("span", {}, c.now ? `Ahora: ${c.now.title}` : "Fuera del aire"),
        el("small", {}, c.next ? `${c.next.start} · ${c.next.title}` : "")))));
  } catch (_) { /* optional */ }
}

function pressNumber(k) {
  buzz();
  if (k === "⌫") typed = typed.slice(0, -1);
  else if (k === "OK") { goTyped(); return; }
  else if (typed.length < 2) typed += k;
  $("typed").textContent = typed || "–";
  clearTimeout(pressNumber.t);
  // like a real remote: a moment after the last digit, it changes
  if (typed) pressNumber.t = setTimeout(goTyped, 1600);
}

function goTyped() {
  clearTimeout(pressNumber.t);
  const n = Number(typed);
  typed = "";
  $("typed").textContent = "–";
  if (!n) return;
  if (!channels.some((c) => c.number === n)) { toast(`No hay canal ${n}`); return; }
  send("channel", n);
}

async function setTimer(minutes) {
  buzz();
  try {
    const r = await api("/api/sleep-timer", { json: { minutes } });
    power = r.power;
    toast(minutes ? `La tele se apaga en ${minutes} minutos` : "Temporizador cancelado");
    refresh();
  } catch (e) { toast(e.message); }
}

async function sendMessage() {
  const text = $("msg").value.trim();
  if (!text) return;
  try {
    await api("/api/message", { json: { text } });
    $("msg").value = "";
    toast("Mensaje enviado");
  } catch (e) { toast(e.message); }
}

async function togglePower() {
  if (!power) return;
  const on = power.state === "on";
  if (on && !confirm("¿Apagar la tele hasta mañana?")) return;
  buzz();
  try {
    const r = await api("/api/power", { json: { mode: on ? "off" : (power.reason === "bedtime" ? "on" : "auto") } });
    power = r.power;
    toast(on ? "Tele apagada hasta mañana" : "Tele encendida");
    setTimeout(refresh, 1500);
  } catch (e) { toast(e.message); }
}

async function start() {
  $("login").hidden = true;
  $("remote").hidden = false;
  // power, timer and messages are for parents
  $("power").hidden = role !== "parent";
  $("parents").hidden = role !== "parent";
  try {
    channels = (await api("/api/remote-channels")).channels;
  } catch (e) { toast(e.message); }
  drawChannels();
  refresh();
  loadNowNext();
  clearInterval(start.timer);
  start.timer = setInterval(() => { if (!document.hidden) refresh(); }, 5000);
  clearInterval(start.nn);
  start.nn = setInterval(() => { if (!document.hidden) loadNowNext(); }, 60000);
}

document.addEventListener("DOMContentLoaded", async () => {
  $("login-keys").replaceChildren(...["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
    .map((k) => el("button", { type: "button", onclick: () => press(k) }, k)));
  $("tv-keys").replaceChildren(...["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", ""]
    .map((k) => el("button", { type: "button", onclick: () => k && digit(k === "⌫" ? "clear" : k) }, k)));
  document.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => send(b.dataset.a)));
  $("power").addEventListener("click", togglePower);
  $("num-keys").replaceChildren(...["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
    .map((k) => el("button", { type: "button", onclick: () => pressNumber(k) }, k)));
  $("numbers-toggle").addEventListener("click", () => { $("numbers").hidden = !$("numbers").hidden; });
  $("prev").addEventListener("click", () => {
    if (previous === null) { toast("Todavía no cambiaste de canal"); return; }
    send("channel", previous);
  });
  document.querySelectorAll("[data-timer]").forEach((b) => b.addEventListener("click", () => setTimer(Number(b.dataset.timer))));
  $("msg-send").addEventListener("click", sendMessage);
  $("msg").addEventListener("keydown", (e) => { if (e.key === "Enter") sendMessage(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("remote").hidden) refresh(); });
  try {
    const s = await api("/api/remote-session");
    role = s.role;
    $("login-hint").textContent = s.mode === "kids" ? "Ingresa tu PIN" : "Ingresa el PIN de padres";
    if (role) start(); else showLogin();
  } catch (_) { showLogin(); }
});

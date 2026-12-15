"use strict";
// TV options, guide channel, backup and USB import.
// Uses $, api, el, toast, formatSize, loadChannels and channelsCache from app.js.

// ---------- TV options ----------

function convertingText(c) {
  if (!c) return "";
  const n = c.waiting.length + (c.current ? 1 : 0);
  if (!n) return "";
  if (c.paused) return `${n} video(s) esperan la noche para convertirse.`;
  const name = c.current ? c.current.split("/").pop() : "";
  return `Convirtiendo ${n} video(s)${name ? ` · ahora: ${name}` : ""}`;
}

let tvCache = null;

function fillSelect(id, options, value) {
  $(id).replaceChildren(...Object.entries(options).map(([k, v]) => el("option", { value: k }, v)));
  $(id).value = value;
}

async function loadTvSettings() {
  try {
    const s = await api("/api/tv-settings");
    tvCache = s;
    fillSelect("tv-transition", s.transitions, s.transition);
    fillSelect("tv-display", s.display_modes, s.display);
    fillSelect("rc-mode", s.remote_modes, s.remote_access);
    $("tv-vstart").value = s.volume_start;
    $("tv-vmax").value = s.volume_max;
    showVolumes();
    const limit = $("tv-limit");
    if (![...limit.options].some((o) => Number(o.value) === s.daily_limit)) {
      limit.append(el("option", { value: String(s.daily_limit) }, `${s.daily_limit} minutos`));
    }
    limit.value = String(s.daily_limit);
    $("tv-watched").textContent = `Hoy la tele ha estado prendida ${fmtMinutes(s.watched_today)}.`;
    $("tv-convert").checked = s.convert;
    $("tv-normalize").checked = s.normalize;
    $("tv-convert-when").value = s.convert_when;
    $("tv-pin").value = "";
    $("tv-pin").placeholder = s.channel_pin_set ? "•••• (déjalo vacío para no cambiarlo)" : "Sin PIN";
    $("tv-converting").textContent = convertingText(s.converting);
    $("rc-pin").value = "";
    $("rc-pin").placeholder = s.kids_pin_set ? "•••• (déjalo vacío para no cambiarlo)" : "Ej: 2580";
    $("rc-pin-field").hidden = s.remote_access !== "kids";
    $("bk-auto").checked = s.auto_backup;
    $("upd-auto").checked = s.auto_update;
  } catch (e) { $("tv-msg").textContent = e.message; }
}

function showVolumes() {
  $("tv-vstart-v").textContent = `${$("tv-vstart").value} %`;
  $("tv-vmax-v").textContent = `${$("tv-vmax").value} %`;
}

async function putTv(body, msgId, okText) {
  $(msgId).textContent = "";
  try {
    await api("/api/tv-settings", { method: "PUT", json: body });
    if (okText) toast(okText);
    loadTvSettings();
    return true;
  } catch (e) { $(msgId).textContent = e.message; return false; }
}

async function saveTvSettings() {
  const body = {
    transition: $("tv-transition").value,
    display: $("tv-display").value,
    volume_start: Number($("tv-vstart").value),
    volume_max: Number($("tv-vmax").value),
    daily_limit: Number($("tv-limit").value),
    convert: $("tv-convert").checked,
    normalize: $("tv-normalize").checked,
    convert_when: $("tv-convert-when").value,
  };
  const pin = $("tv-pin").value.trim();
  if (pin) body.channel_pin = pin;
  const restart = tvCache && body.transition !== tvCache.transition;
  await putTv(body, "tv-msg", restart ? "Opciones guardadas. La tele se reinicia en unos segundos." : "Opciones guardadas");
}

async function saveRemoteAccess() {
  const body = { remote_access: $("rc-mode").value };
  const pin = $("rc-pin").value.trim();
  if (pin) body.kids_pin = pin;
  await putTv(body, "rc-msg", "Control remoto guardado");
}

// ---------- Estado de la tele ----------

function statusLine(ok, text) {
  return el("li", { class: ok === true ? "ok" : ok === false ? "bad" : "" }, ic(ok === true ? "circle-check" : ok === false ? "triangle-alert" : "clock"), ` ${text}`);
}

async function loadStatus() {
  $("st-summary").replaceChildren(el("p", { class: "muted" }, "Revisando…"));
  try {
    const d = await api("/api/diagnostics");
    const problems = d.channels.filter((c) => c.problem);
    const lines = [
      statusLine(d.engine.online, d.engine.online ? "El motor de la tele responde." : "El motor de la tele no responde."
        + (d.watchdog.restarts ? ` Se reinició solo ${d.watchdog.restarts} vez/veces.` : "")),
      statusLine(problems.length === 0, problems.length ? `${problems.length} canal(es) con problemas.` : "Todos los canales tienen programación."),
    ];
    if (d.display && d.display.external) {
      const soundOk = d.display.sound === "tv" || d.display.mode === "laptop";
      lines.push(statusLine(soundOk, `Pantalla: ${d.display.external} (HDMI) · sonido: ${d.display.sound === "tv" ? "por la tele" : "no pasó a la tele (¿el cable o la tele no llevan sonido?)"}.`));
    }
    else if (d.display) lines.push(statusLine(null, "Pantalla: la del computador (no hay HDMI conectado)."));
    const cn = d.control_name || {};
    if (cn.service !== "no disponible") lines.push(statusLine(cn.resolves !== false && cn.service === "active",
      cn.service === "active" ? `control.local anunciado${cn.address ? ` (${cn.address})` : ""}.` : "control.local no está anunciado en la red."));
    const conv = convertingText(d.converting);
    if (conv) lines.push(statusLine(null, conv));
    lines.push(statusLine(null, `Disco: ${formatSize(d.disk.free)} libres · versión ${d.version}.`));
    $("st-summary").replaceChildren(el("ul", { class: "status-list" }, ...lines));
    const chRows = d.channels.map((c) => el("li", { class: c.problem ? "bad" : "ok" },
      ic(c.problem ? "triangle-alert" : "circle-check"), ` ${c.number} · ${c.long_name}: `,
      el("span", { class: "muted" }, c.problem || (c.now ? `ahora "${c.now}"` : "programación armada") + (c.schedule_until ? ` · hasta ${c.schedule_until.slice(5)}` : ""))));
    const events = d.events.length ? d.events.map((e) => el("li", { class: e.level === "error" || e.level === "warn" ? "bad" : "" },
      el("small", { class: "muted" }, `${e.time.slice(5, 16).replace("T", " ")} `), e.message)) : [el("li", { class: "muted" }, "Sin novedades.")];
    $("st-body").replaceChildren(el("h4", {}, "Canales"), el("ul", { class: "status-list" }, ...chRows),
      el("h4", {}, "Lo último que pasó"), el("ul", { class: "status-list" }, ...events));
  } catch (e) {
    $("st-summary").replaceChildren(el("p", { class: "error" }, e.message));
  }
}

async function repairTv() {
  if (!confirm("¿Reparar? Se revisan todos los videos y se rearma la programación. La tele se reinicia unos segundos al final.")) return;
  try {
    const r = await api("/api/repair", { method: "POST" });
    toast(`Reparando ${r.channels} canales… revisa el estado en un par de minutos.`);
    setTimeout(loadStatus, 4000);
  } catch (e) { toast(e.message); }
}

async function loadBackups() {
  try {
    const r = await api("/api/backups");
    $("bk-list").replaceChildren(...r.backups.map((b) => el("li", {},
      el("span", {}, ic("save"), ` ${b.date.replace("T", " ")}`), el("small", { class: "muted" }, ` ${formatSize(b.size)}`),
      el("a", { class: "btn small ghost", href: `/api/backups/${encodeURIComponent(b.name)}`, download: b.name }, "Descargar"))));
  } catch (_) { /* optional */ }
}

// ---------- Control: timer, message, what's on ----------

function showTimer(power) {
  const t = power && power.timer;
  $("timer-cancel").hidden = !t;
  $("timer-line").textContent = t ? `La tele se apaga a las ${t.slice(11, 16)}.` : "";
}

async function setTimer(minutes) {
  try {
    const r = await api("/api/sleep-timer", { json: { minutes } });
    showTimer(r.power);
    toast(minutes ? `La tele se apaga en ${minutes} minutos` : "Temporizador cancelado");
  } catch (e) { toast(e.message); }
}

async function sendMessage() {
  const text = $("msg-text").value.trim();
  if (!text) return;
  try {
    await api("/api/message", { json: { text } });
    $("msg-text").value = "";
    toast("Mensaje enviado a la tele");
  } catch (e) { toast(e.message); }
}

async function loadNowNext() {
  try {
    const r = await api("/api/now-next");
    $("now-next").replaceChildren(...r.channels.map((c) => el("div", { class: "nn-row" },
      el("b", { class: "nn-num" }, String(c.number)),
      el("div", { class: "nn-text" }, el("b", {}, c.long_name),
        el("span", {}, c.now ? `Ahora: ${c.now.title} (hasta ${c.now.end})` : "Fuera del aire"),
        el("small", { class: "muted" }, c.next ? `Después: ${c.next.title} · ${c.next.start}` : "")))));
  } catch (_) { /* the TV may be restarting */ }
}

async function removeChannelPin() {
  if (!confirm("¿Quitar el PIN de canales? Los canales con candado se verán sin pedir nada.")) return;
  try {
    await api("/api/tv-settings", { method: "PUT", json: { channel_pin: "" } });
    toast("PIN de canales quitado");
    loadTvSettings();
  } catch (e) { $("tv-msg").textContent = e.message; }
}

async function convertAll() {
  if (!confirm("Se revisan todos los videos y se convierten los que haga falta. En un computador lento puede tardar horas (la tele sigue funcionando). ¿Seguir?")) return;
  try {
    const r = await api("/api/library/convert", { json: {} });
    toast(`${r.queued} videos en revisión`);
    loadTvSettings();
  } catch (e) { toast(e.message); }
}

// ---------- guide channel ----------

function renderGuideMusic(music) {
  $("guide-music").replaceChildren(...(music.length ? music : []).map((m) => el("li", {},
    el("span", {}, ic("music"), ` ${m.name}`), el("small", { class: "muted" }, ` ${formatSize(m.size)}`),
    el("button", { class: "btn small danger", type: "button", "aria-label": `Borrar ${m.name}`,
      onclick: () => deleteGuideMusic(m.name) }, ic("x")))));
  if (!music.length) $("guide-music").append(el("li", { class: "muted small" }, "Sin música: la guía se ve en silencio."));
}

async function loadGuide() {
  try {
    const g = await api("/api/guide");
    $("guide-on").checked = g.enabled;
    $("guide-number").value = g.number ?? 1;
    renderGuideMusic(g.music);
  } catch (e) { $("guide-msg").textContent = e.message; }
}

async function saveGuide() {
  $("guide-msg").textContent = "";
  try {
    await api("/api/guide", { method: "PUT", json: { enabled: $("guide-on").checked, number: Number($("guide-number").value) || 1 } });
    toast($("guide-on").checked ? "Canal guía listo. La tele se reinicia en unos segundos." : "Canal guía quitado");
    loadGuide();
    loadChannels().catch(() => {});
  } catch (e) { $("guide-msg").textContent = e.message; }
}

async function uploadGuideMusic(file) {
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  try {
    const resp = await fetch("/api/guide/music", { method: "POST", body: form, credentials: "same-origin" });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Error ${resp.status}`);
    renderGuideMusic(data.music);
    toast("Música agregada a la guía");
  } catch (e) { $("guide-msg").textContent = e.message; }
}

async function deleteGuideMusic(name) {
  try {
    const data = await api("/api/guide/music/delete", { json: { name } });
    renderGuideMusic(data.music);
  } catch (e) { $("guide-msg").textContent = e.message; }
}

// ---------- backup ----------

async function restoreBackup(file) {
  if (!file) return;
  if (!confirm(`¿Restaurar "${file.name}"? Los canales y horarios se reemplazan por los del respaldo. Los videos no se tocan.`)) return;
  const form = new FormData();
  form.append("file", file);
  $("backup-msg").textContent = "Restaurando…";
  try {
    const resp = await fetch("/api/backup", { method: "POST", body: form, credentials: "same-origin" });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Error ${resp.status}`);
    $("backup-msg").textContent = "";
    toast(`Respaldo restaurado: ${data.channels} canales. La tele se reinicia.`);
    openMoreTab();
  } catch (e) { $("backup-msg").textContent = e.message; }
}

// ---------- USB stick ----------

const usbState = { device: null, files: [], timer: null };

async function usbRefresh() {
  $("usb-status").textContent = "Buscando…";
  try {
    const r = await api("/api/usb");
    showUsbJob(r.job);
    if (!r.drives.length) {
      $("usb-drives").replaceChildren(el("p", { class: "muted" }, "No encuentro ningún pendrive. Conéctalo al computador de la tele y vuelve a buscar."));
      $("usb-browser").hidden = true;
      if (!r.job.running) $("usb-status").textContent = "";
      return;
    }
    $("usb-drives").replaceChildren(...r.drives.map((d) => el("button", {
      class: "chbtn" + (d.device === usbState.device ? " active" : ""), type: "button", onclick: () => usbOpen(d.device),
    }, el("span", { class: "num" }, ic("usb")), `${d.label} · ${formatSize(d.size)}`)));
    if (!r.job.running) $("usb-status").textContent = "";
  } catch (e) { $("usb-status").textContent = e.message; }
}

async function usbOpen(device) {
  usbState.device = device;
  $("usb-status").textContent = "Abriendo el pendrive…";
  try {
    const r = await api("/api/usb/open", { json: { device } });
    usbState.files = r.files;
    $("usb-all").checked = false;
    let lastFolder = null;
    const rows = [];
    for (const f of r.files) {
      if (f.folder !== lastFolder) { rows.push(el("div", { class: "usb-folder" }, ic("folder"), ` ${f.folder || "(principal)"}`)); lastFolder = f.folder; }
      rows.push(el("label", { class: "switch usb-file" }, el("input", { type: "checkbox", value: f.path }),
        ` ${f.name} `, el("small", { class: "muted" }, formatSize(f.size))));
    }
    $("usb-files").replaceChildren(...(rows.length ? rows : [el("p", { class: "muted" }, "Este pendrive no tiene videos.")]));
    $("usb-browser").hidden = false;
    $("usb-status").textContent = `${r.files.length} videos encontrados.`;
  } catch (e) { $("usb-status").textContent = e.message; }
}

function showUsbJob(job) {
  if (!job || (!job.running && !job.finished_at)) return;
  if (job.running) {
    const pct = job.bytes_total ? Math.round((job.bytes_done / job.bytes_total) * 100) : 0;
    $("usb-status").textContent = `Copiando ${job.done + 1} de ${job.total} (${pct}%): ${job.current || ""}`;
    clearTimeout(usbState.timer);
    usbState.timer = setTimeout(async () => {
      try { showUsbJob(await api("/api/usb/import")); } catch (_) { /* ignore */ }
    }, 2000);
  } else if (usbState.timer) {
    usbState.timer = null;
    const errs = job.errors.length ? ` (${job.errors.length} con error)` : "";
    say($("usb-status"), "circle-check", `Listo: ${job.done} videos copiados${errs}. Ya puedes expulsar el pendrive.`);
    refreshAfterChange().catch(() => {});
  }
}

async function usbImport() {
  const files = [...$("usb-files").querySelectorAll("input:checked")].map((i) => i.value);
  if (!files.length) { toast("Elige al menos un video"); return; }
  const target = currentUploadTarget();
  if (!target) { toast("Primero abre la carpeta de la biblioteca donde quieres copiarlos"); return; }
  const { channel, tag } = target;
  try {
    const r = await api("/api/usb/import", { json: { device: usbState.device, files, channel, tag } });
    usbState.timer = 1;
    showUsbJob(r.job);
  } catch (e) { $("usb-status").textContent = e.message; }
}

async function usbEject() {
  try {
    await api("/api/usb/eject", { json: { device: usbState.device } });
    usbState.device = null;
    $("usb-browser").hidden = true;
    $("usb-status").textContent = "Ya puedes sacar el pendrive.";
    usbRefresh();
  } catch (e) { $("usb-status").textContent = e.message; }
}

// ---------- wiring ----------

(function wireExtras() {
  $("tv-save").addEventListener("click", saveTvSettings);
  $("tv-vstart").addEventListener("input", showVolumes);
  $("tv-vmax").addEventListener("input", showVolumes);
  $("rc-save").addEventListener("click", saveRemoteAccess);
  $("rc-mode").addEventListener("change", (e) => { $("rc-pin-field").hidden = e.target.value !== "kids"; });
  $("st-refresh").addEventListener("click", loadStatus);
  $("st-repair").addEventListener("click", repairTv);
  $("bk-auto").addEventListener("change", (e) => putTv({ auto_backup: e.target.checked }, "backup-msg", "Guardado"));
  $("upd-auto").addEventListener("change", (e) => putTv({ auto_update: e.target.checked }, "upd-error", "Guardado"));
  document.querySelectorAll("[data-timer]").forEach((b) => b.addEventListener("click", () => setTimer(Number(b.dataset.timer))));
  $("msg-send").addEventListener("click", sendMessage);
  $("msg-text").addEventListener("keydown", (e) => { if (e.key === "Enter") sendMessage(); });
  $("tv-convert-all").addEventListener("click", convertAll);
  $("tv-pin").addEventListener("keydown", (e) => { if (e.key === "Delete") removeChannelPin(); });
  const pinCard = $("tv-pin").closest(".field");
  pinCard.after(el("button", { class: "btn small ghost", type: "button", onclick: removeChannelPin }, "Quitar PIN de canales"));
  $("guide-save").addEventListener("click", saveGuide);
  $("guide-music-file").addEventListener("change", (e) => { uploadGuideMusic(e.target.files[0]); e.target.value = ""; });
  $("backup-file").addEventListener("change", (e) => { restoreBackup(e.target.files[0]); e.target.value = ""; });
  $("usb-refresh").addEventListener("click", usbRefresh);
  $("usb-import").addEventListener("click", usbImport);
  $("usb-eject").addEventListener("click", usbEject);
  $("usb-all").addEventListener("change", (e) => {
    $("usb-files").querySelectorAll("input[type=checkbox]").forEach((b) => { b.checked = e.target.checked; });
  });
}());

// ---------- Comerciales: the break every channel shares, and its music ----------

let tandaCache = null;
let tandaPoll = null;

async function openTandaTab() {
  redrawCurrent = drawTanda;
  await drawTanda();
}

async function drawTanda() {
  const root = $("tanda");
  try {
    tandaCache = await api("/api/tanda");
  } catch (e) {
    root.replaceChildren(el("p", { class: "error" }, e.message));
    return;
  }
  const t = tandaCache;
  const parts = [];

  // where they play
  parts.push(el("div", { class: "card" },
    el("h2", {}, ic("tv"), " Dónde salen"),
    el("p", { class: "muted" }, t.channels.length
      ? `Las tandas de ${t.channels.join(", ")} usan estos comerciales.`
      : "Ningún canal pasa comerciales todavía. Actívalos en Canales › (el canal) › Comerciales."),
    el("p", { class: "muted small" }, "Cada tanda abre con \"Ya volvemos\" y cierra con \"A continuación\". Cuándo y cuánto duran se elige en cada canal; ahí también puedes crear pautas propias para algunos bloques.")));

  // T-Rex Bites' ready-made commercials
  const on = el("input", { type: "checkbox" });
  on.checked = t.ready.enabled;
  on.addEventListener("change", async () => {
    try {
      await api("/api/tanda/ready", { method: "PUT", json: { enabled: on.checked } });
      toast(on.checked ? "Los comerciales de T-Rex Bites vuelven a las tandas" : "Comerciales de T-Rex Bites apagados");
      drawTanda();
    } catch (e) { on.checked = !on.checked; toast(e.message); }
  });
  parts.push(el("div", { class: "card" },
    el("h2", {}, ic("sparkles"), " Comerciales de T-Rex Bites"),
    el("p", { class: "muted small" }, "Comerciales cortos con buenos hábitos, hechos para la tele. Rellenan las tandas entre programas."),
    el("label", { class: "switch" }, on, " Pasarlos en las tandas"),
    t.ready.items.length
      ? el("ul", { class: "ready-list" }, ...t.ready.items.map((r) => el("li", {},
        el("b", {}, r.title), r.seconds ? el("span", { class: "muted small" }, ` · ${r.seconds} s`) : "",
        r.about ? el("div", { class: "muted small" }, r.about) : "")))
      : el("p", { class: "muted small" }, "Llegan con las actualizaciones.")));

  // the person's own commercials
  parts.push(el("div", { class: "card" }, folderView("", t.folder, {
    title: "Tus comerciales", icon: "upload", where: "Comerciales", showWhen: true, small: true,
    subtitle: "Los que suben ustedes. Salen en todos los canales.",
  })));

  // the music under the ready-made commercials and the cortinillas
  const m = t.music;
  const file = el("input", { type: "file", accept: "audio/mpeg,audio/mp4,audio/ogg,audio/wav,.mp3,.m4a,.ogg,.wav", hidden: true });
  file.addEventListener("change", async () => {
    const f = file.files[0];
    if (!f) return;
    const data = new FormData();
    data.append("file", f);
    try {
      toast("Subiendo la canción…");
      const r = await api("/api/tanda/music", { method: "POST", body: data });
      toast(r.message);
      drawTanda();
    } catch (e) { toast(e.message); }
  });
  const reset = async () => {
    try {
      const r = await api("/api/tanda/music", { method: "DELETE" });
      toast(r.message);
      drawTanda();
    } catch (e) { toast(e.message); }
  };
  parts.push(el("div", { class: "card" },
    el("h2", {}, ic("music"), " Música de la tanda"),
    el("p", {}, "Suena: ", el("b", {}, m.name)),
    el("p", { class: "muted small" }, "Va debajo de los comerciales de T-Rex Bites y de las cortinillas \"Ya volvemos\" y \"A continuación\". La de T-Rex Bites es original, sin derechos de autor. Si subes otra, usa música que puedas usar (MP3, M4A, OGG o WAV)."),
    m.busy ? el("p", { class: "power-line" }, ic("hourglass"), " Rehaciendo los comerciales con la música nueva…") : "",
    m.error ? el("p", { class: "error" }, `No se pudo usar esa música: ${m.error}`) : "",
    el("div", { class: "btn-row" },
      el("button", { class: "btn", type: "button", onclick: () => file.click() }, ic("upload"), " Subir otra canción"),
      m.custom ? el("button", { class: "btn ghost", type: "button", onclick: reset }, "Volver a la de T-Rex Bites") : ""),
    file));

  root.replaceChildren(...parts);
  clearTimeout(tandaPoll);
  if (m.busy) tandaPoll = setTimeout(() => { if (currentTab === "tanda") drawTanda(); }, 5000);
}

// Screen tests (run by ci/ui-test.sh): every section of the panel on a computer
// and a phone, the main flows, and the phone remote. Any JavaScript error fails.
const { chromium } = require("playwright");

const B = "http://127.0.0.1:8088";
const errors = [];
const check = (ok, what) => { if (!ok) throw new Error(`FALLÓ: ${what}`); console.log(`✅ ${what}`); };

async function newPage(browser, viewport, cookies) {
  const ctx = await browser.newContext({ viewport });
  if (cookies) await ctx.addCookies(cookies);
  const p = await ctx.newPage();
  p.on("pageerror", (e) => errors.push(`${viewport.width}px: ${e.message}`));
  p.on("console", (m) => { if (m.type() === "error" && !/50[0-9]/.test(m.text())) errors.push(`${viewport.width}px: ${m.text()}`); });
  return p;
}

(async () => {
  const browser = await chromium.launch();
  const setup = await newPage(browser, { width: 1280, height: 800 });
  await setup.request.post(B + "/api/login", { data: { pin: "1234" } });
  await setup.request.post(B + "/api/pin", { data: { current_pin: "1234", new_pin: "2468" } });
  await setup.request.post(B + "/api/login", { data: { pin: "2468" } });
  for (const n of ["01 Uno.mp4", "02 Dos.mp4", "03 Tres.mp4"]) {
    await setup.request.post(B + "/api/upload", { multipart: { tag: "dibujos", file: { name: n, mimeType: "video/mp4", buffer: Buffer.from("x".repeat(1000 + n.length)) } } });
  }
  const cookies = await setup.context().cookies();

  for (const viewport of [{ width: 1440, height: 900 }, { width: 400, height: 860 }]) {
    const p = await newPage(browser, viewport, cookies);
    for (const tab of ["remote", "library", "channels", "settings"]) {
      await p.goto(`${B}/#${tab}`);
      await p.waitForTimeout(1200);
      check(await p.isVisible(`#tab-${tab}`), `${viewport.width}px: se ve la sección ${tab}`);
    }
  }

  // computer: library → new program → move videos into it
  const d = await newPage(browser, { width: 1440, height: 900 }, cookies);
  await d.goto(`${B}/#library`);
  await d.waitForTimeout(1200);
  d.once("dialog", (dlg) => dlg.accept("Oliver Tree"));
  await d.click('.tree-add[aria-label="Nuevo programa en Videos musicales"]');
  await d.waitForTimeout(1200);
  await d.click('.tree-item:has-text("Dibujos animados")');
  await d.waitForTimeout(600);
  await d.click(".selall input");
  await d.selectOption("#sel-dest", "|videos_musicales/oliver_tree");
  await d.click("#sel-move");
  await d.waitForTimeout(1500);
  const lib = await (await d.request.get(B + "/api/channels")).json();
  const oliver = lib.library.folders.find((f) => f.tag === "videos_musicales/oliver_tree");
  check(oliver && oliver.videos.filter((v) => !v.placeholder).length === 3, "mover 3 videos al programa nuevo");

  // computer: new channel wizard
  await d.goto(`${B}/#channels`);
  await d.waitForTimeout(1000);
  await d.click(".ch-card.new");
  await d.fill("#wz-name", "Oliver TV");
  await d.click("#wz-next");
  await d.click('.choice[data-kind="allday"]');
  await d.click("#wz-next");
  await d.check('#wz-content input[value="videos_musicales/oliver_tree"]');
  await d.click("#wz-next");
  await d.waitForTimeout(1500);
  check(await d.isVisible("#ch-page"), "crear un canal con el asistente");

  // computer: the schedule editor inside a channel
  await d.click("#ch-back");
  await d.click('.ch-card:has-text("T-Rex TV")');
  await d.waitForTimeout(2500);
  const frame = d.frameLocator(".editor-frame");
  check(await frame.locator(".block").count() > 0, "el editor de programación muestra los bloques");

  // computer: status card
  await d.goto(`${B}/#settings`);
  await d.waitForTimeout(2000);
  check((await d.textContent("#st-summary")).includes("canal"), "Estado de la tele muestra los canales");

  // phone remote (control.local), with a kids' PIN
  await setup.request.put(B + "/api/tv-settings", { data: { remote_access: "kids", kids_pin: "5555" } });
  const kid = await newPage(browser, { width: 400, height: 860 });
  await kid.goto(`${B}/control`);
  await kid.waitForTimeout(800);
  for (const k of ["5", "5", "5", "5", "OK"]) await kid.click(`#login-keys button:has-text("${k}")`);
  await kid.waitForTimeout(1200);
  check(await kid.isVisible("#remote"), "el control entra con el PIN de niños");
  check(!(await kid.isVisible("#power")), "los niños no ven el botón de apagar");
  await kid.click('[data-a="up"]');
  await kid.waitForTimeout(500);

  await browser.close();
  if (errors.length) {
    console.log(errors.join("\n"));
    throw new Error(`FALLÓ: ${errors.length} errores de JavaScript`);
  }
  console.log("✅ pantallas sin errores");
})().catch((e) => { console.error(e.message); process.exit(1); });

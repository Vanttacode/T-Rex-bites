"""T-Rex Bites panel: the web page parents open at http://trexbites.local."""

from .core import *  # noqa: F401,F403
from . import activacion, core, nextup, routes_channels, routes_library, routes_settings, routes_tanda, routes_tv, routes_watch, tanda


WATCHDOG_FAILURES = 4  # passes of LOOP_SECONDS without an answer from the player (~80 s)


async def watchdog(app_, power):
    """The player stopped answering while the TV should be on: start it again."""
    dog = app_.state.watchdog
    if power["state"] != "on" or POWER_BACKEND != "systemd":
        dog["failures"] = 0
        return
    try:
        await app_.state.fs42.status()
        if dog["failures"] >= WATCHDOG_FAILURES:
            log_event("ok", "La tele volvió a responder.")
        dog["failures"] = 0
        return
    except FS42Error:
        dog["failures"] += 1
    if dog["failures"] == WATCHDOG_FAILURES:
        log_event("warn", "El motor de la tele no responde: lo reinicio.")
        try:
            await asyncio.to_thread(app_.state.tv_power.restart_tv, True)
            dog["restarts"] += 1
            dog["last_restart"] = dt.datetime.now().isoformat(timespec="seconds")
        except (RuntimeError, OSError) as e:
            log_event("error", f"No se pudo reiniciar el motor de la tele: {e}")
    elif dog["failures"] > WATCHDOG_FAILURES * 4:
        dog["failures"] = WATCHDOG_FAILURES - 1  # try again in a while


async def night_jobs(app_, now):
    """Weekly backup and (if turned on) updates, at night."""
    settings = tv_settings(app_.state.panel)
    night = app_.state.night
    if settings.get("auto_backup") and now.hour == 3 and night["backup_day"] != now.date():
        night["backup_day"] = now.date()
        try:
            made = await asyncio.to_thread(auto_backup, app_, now)
            if made:
                log_event("ok", f"Respaldo automático guardado: {made.name}")
        except OSError as e:
            log_event("error", f"No se pudo guardar el respaldo automático: {e}")
    feed = app_.state.tvfeed
    if TV_FEED_BACKEND != "none" and feed.due(now):
        # new week of T-REX BITES TV (runs in the background: downloads can take a while)
        async def run():
            msg = await feed.sync(lambda week, tags: save_trexbites_tv(app_, week, tags), now)
            log_event("ok" if feed.state().get("status") == "ok" else "warn", msg)
        asyncio.create_task(run())
    if settings.get("auto_update") and now.hour == 4 and night["update_day"] != now.date():
        night["update_day"] = now.date()
        await auto_update(app_)


NEXT_UP_EVERY = 600


async def license_tick(app_):
    """Activation: ask the server until the box is activated; check it once a night."""
    if core.LICENSE_BACKEND == "none":
        return
    happened = await app_.state.activation.tick()
    if happened == "activada":
        log_event("ok", "¡Tele activada! Ya puede funcionar.")
    elif happened == "anulada":
        log_event("error", "La licencia de esta tele fue anulada: la tele se detuvo.")


async def tv_loop(app_):
    last_sample = 0.0
    last_next_up = 0.0
    while True:
        try:
            if WIFI_BACKEND == "nmcli":
                await asyncio.to_thread(app_.state.wifi.tick)
                if app_.state.wifi.just_connected:
                    await announce_address(app_)
            power = await apply_power(app_)
            await watchdog(app_, power)
            if power["state"] == "on" and time.monotonic() - last_sample >= 60:
                last_sample = time.monotonic()
                try:
                    status = await app_.state.fs42.status()
                    await asyncio.to_thread(app_.state.history.record_minute, dt.datetime.now(), status)
                except FS42Error:
                    pass
            await license_tick(app_)
            await night_jobs(app_, dt.datetime.now())
            if time.monotonic() - last_next_up >= NEXT_UP_EVERY:
                # new videos in a program: its "A continuación" clip shows them
                last_next_up = time.monotonic()
                next_up_refresh(app_)
        except Exception:  # the loop must survive anything; the next pass retries
            log.exception("tv loop pass failed")
        await asyncio.sleep(LOOP_SECONDS)


@asynccontextmanager
async def lifespan(app_):
    app_.state.loop = asyncio.get_running_loop()
    task = asyncio.create_task(tv_loop(app_))
    app_.state.tanda.sync_later()  # new commercials or music after an update
    yield
    task.cancel()


app = FastAPI(title="T-Rex Bites", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

app.state.panel = PanelState(STATE_PATH)
app.state.fs42 = FS42Client(FS42_URL, FS42_DIR)
app.state.history = History(HISTORY_PATH)
app.state.tv_power = bedtime.TVPower()
app.state.wifi = WifiManager(state_dir=STATE_PATH.parent)
app.state.updates = updates.UpdateChecker()
app.state.power = {"state": "on", "reason": None, "until": None}
app.state.media = media.MediaInfo(MEDIA_CACHE)
app.state.thumbs = media.Thumbnails(THUMBS_DIR)
app.state.converter = media.Converter(
    app.state.media, lambda: tv_settings(app.state.panel), _converted, allowed=convert_allowed
)
if REFRESH_SCRIPT.is_file() and (FS42_DIR / "env" / "bin" / "python3").is_file():
    # refresh channels without cutting what is on the air
    app.state.fs42.refresh_cmd = [str(FS42_DIR / "env" / "bin" / "python3"), str(REFRESH_SCRIPT)]
app.state.next_up = nextup.NextUp(
    FS42_DIR, MEDIA_ASSETS, STATIC_DIR / "fonts" / "fredoka-latin-700-normal.woff2",
    next_up_videos, next_up_label, app.state.media, on_new=next_up_new,
)
app.state.tanda = tanda.Tanda(FS42_DIR, MEDIA_ASSETS, STATE_DIR, bump_folders, on_change=tanda_changed)
app.state.watchdog = {"failures": 0, "restarts": 0, "last_restart": None}
app.state.tvfeed = tvfeed.TVFeed(FS42_DIR, TV_FEED_STATE, tvfeed.feed_url(TREX_CONF, updates.DEFAULT_REPO))
app.state.night = {"backup_day": None, "update_day": None}
app.state.usb_job = usb.ImportJob()
app.state.activation = activacion.Activation(activacion.server_url(TREX_CONF), _current_version())

if POWER_BACKEND == "systemd":
    # restart the TV's own services directly: the player and the on-screen logo
    # only read channel names and logos when they start
    app.state.fs42.restart_fn = app.state.tv_power.restart_tv


@app.get("/", include_in_schema=False)
async def index(request: Request):
    """http://control.local is the phone remote; http://trexbites.local the full panel."""
    if is_remote_host(request):
        return FileResponse(STATIC_DIR / "remote.html", headers={"Cache-Control": "no-cache"})
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/control", include_in_schema=False)
async def remote_page():
    """The remote also lives here, for phones that don't find control.local."""
    return FileResponse(STATIC_DIR / "remote.html", headers={"Cache-Control": "no-cache"})


@app.get("/programacion", include_in_schema=False)
async def schedule_editor():
    """The timeline editor, made for a computer screen."""
    return FileResponse(STATIC_DIR / "programacion.html", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest(request: Request):
    name = "remote.webmanifest" if is_remote_host(request) else "manifest.webmanifest"
    return FileResponse(STATIC_DIR / name, media_type="application/manifest+json")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def only_when_activated(request: Request, call_next):
    """A box that is not activated answers only logging in, the WiFi and the activation."""
    path = request.url.path
    if path.startswith("/api/") and not path.startswith(NOT_ACTIVATED_API) and not is_activated():
        return JSONResponse({"detail": "Esta tele no está activada.", "activacion": license_info()}, status_code=403)
    return await call_next(request)


@app.get("/api/licencia")
async def license_status():
    return license_info()


@app.post("/api/licencia/revisar")
async def license_check_now(request: Request):
    """"Ya me activaron": ask the server now (and every minute for a while)."""
    if core.LICENSE_BACKEND != "none" and license_info()["estado"] != "activa":
        request.app.state.activation.ask_soon()
        await license_tick(request.app)
    return license_info()


@app.exception_handler(StarletteHTTPException)
async def not_found_to_panel(request: Request, exc: StarletteHTTPException):
    """Unknown pages open the panel. While the setup network is on, phones check
    pages like connectivitycheck.gstatic.com/generate_204 to detect a "captive
    portal": answering with the panel makes the setup page open by itself."""
    if exc.status_code == 404 and request.method == "GET" and not request.url.path.startswith("/api/"):
        if request.app.state.wifi.status_cache.get("hotspot"):
            return RedirectResponse(f"http://{HOTSPOT_IP}/", status_code=302)
        return RedirectResponse("/", status_code=302)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


class PinBody(BaseModel):
    pin: str


class ChangePinBody(BaseModel):
    current_pin: str
    new_pin: str


@app.get("/api/session")
async def session_info(request: Request):
    state = panel_state(request)
    return {
        "logged_in": state.valid_session(request.cookies.get(SESSION_COOKIE)),
        "pin_is_default": state.pin_is_default,
        "activacion": license_info(),
    }


@app.post("/api/login")
async def login(body: PinBody, request: Request):
    ip = _client_ip(request)
    if _login_blocked(ip):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espera 5 minutos.")
    state = panel_state(request)
    if not state.check_pin(body.pin):
        _login_failures[ip].append(time.monotonic())
        raise HTTPException(status_code=401, detail="PIN incorrecto.")
    _login_failures.pop(ip, None)
    response = JSONResponse({"ok": True, "pin_is_default": state.pin_is_default})
    set_session_cookie(response, state)
    return response


@app.post("/api/logout")
async def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.post("/api/pin", dependencies=[Depends(require_session)])
async def change_pin(body: ChangePinBody, request: Request):
    state = panel_state(request)
    if not state.check_pin(body.current_pin):
        raise HTTPException(status_code=401, detail="El PIN actual no es correcto.")
    try:
        state.set_pin(body.new_pin)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    response = JSONResponse({"ok": True, "pin_is_default": state.pin_is_default})
    set_session_cookie(response, state)
    return response


@app.post("/api/remote/{action}", dependencies=[Depends(require_remote)])
async def remote(action: str, request: Request, channel: int | None = None):
    if action == "guide" and channels.find_guide(channels.load_stations(FS42_DIR / "confs")) is None:
        raise HTTPException(status_code=400, detail="La guía está apagada. Actívala en el panel: Ajustes, Guía de canales.")
    try:
        result = await fs42_client(request).remote(action, channel)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FS42Error as e:
        raise HTTPException(status_code=502, detail=str(e))
    message = result.get("message") if isinstance(result, dict) else None
    return {"ok": True, "message": message} if message else {"ok": True}


@app.get("/api/remote-channels", dependencies=[Depends(require_remote)])
async def remote_channels():
    """What the phone remote needs: just the channels, no video lists."""
    result = []
    for conf in channels.load_stations(FS42_DIR / "confs"):
        if channels.is_channel(conf):
            result.append(
                {
                    "name": conf["network_name"],
                    "long_name": conf.get("network_long_name") or conf["network_name"],
                    "number": conf.get("channel_number"),
                    "custom_logo": channels.logo_file(conf, FS42_DIR) is not None,
                }
            )
        elif conf.get("network_type") == "guide":
            result.append(
                {
                    "name": conf["network_name"],
                    "long_name": "Guía de canales",
                    "number": conf.get("channel_number"),
                    "guide": True,
                    "custom_logo": False,
                }
            )
    result.sort(key=lambda c: c["number"] or 0)
    return {"channels": result}


@app.get("/api/status", dependencies=[Depends(require_remote)])
async def status(request: Request):
    client = fs42_client(request)
    try:
        player = await client.status()
        online = "error" not in player
    except FS42Error:
        player, online = {}, False
    return {"online": online, "player": player, "rebuilds": client.rebuilds, "power": request.app.state.power}


@app.post("/api/remote/digit/{digit}", dependencies=[Depends(require_remote)])
async def remote_digit(digit: str, request: Request):
    """Type the channel PIN on the TV from the phone."""
    if digit == "clear":
        path = "/player/parental/clear"
    elif len(digit) == 1 and digit.isdigit():
        path = f"/player/parental/digit/{digit}"
    else:
        raise HTTPException(status_code=400, detail="Número inválido.")
    try:
        await fs42_client(request).request("POST", path)
    except FS42Error as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"ok": True}


core.APP = app
for _module in (routes_library, routes_channels, routes_settings, routes_tanda, routes_tv, routes_watch):
    app.include_router(_module.router)

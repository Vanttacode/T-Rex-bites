"""Settings: bedtime, history, WiFi, updates, TV options and backup."""

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()


class PowerBody(BaseModel):
    mode: str


@router.get("/api/bedtime", dependencies=[Depends(require_session)])
async def get_bedtime(request: Request):
    power = await apply_power(request.app)
    return {"settings": bedtime_settings(panel_state(request)), "power": power}


@router.put("/api/bedtime", dependencies=[Depends(require_session)])
async def put_bedtime(body: dict, request: Request):
    try:
        settings = bedtime.clean_settings(body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    panel_state(request).set("bedtime", settings)
    power = await apply_power(request.app)
    return {"settings": settings, "power": power}


@router.post("/api/power", dependencies=[Depends(require_session)])
async def set_power(body: PowerBody, request: Request):
    state = panel_state(request)
    if body.mode == "auto":
        state.set("power_override", None)
    else:
        try:
            override = bedtime.make_override(body.mode, dt.datetime.now(), bedtime_settings(state))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        state.set("power_override", override)
    return {"power": await apply_power(request.app)}


@router.get("/api/history", dependencies=[Depends(require_session)])
async def get_history(request: Request, days: int = 7):
    days = max(1, min(days, 31))
    names = {c["name"]: c["long_name"] for c in all_channels()}
    summary = request.app.state.history.summary(dt.date.today(), days)
    for day in summary:
        for program in day["programs"]:
            program["channel_name"] = names.get(program["network"], program["network"])
    return {"days": summary}


class WifiConnectBody(BaseModel):
    ssid: str
    password: str = ""


def _wifi_info(app_):
    wifi = app_.state.wifi
    return {
        **wifi.status_cache,
        "networks": wifi.networks,
        "connecting": wifi.connecting,
        "last_error": wifi.last_error,
        "needs_setup": wifi.needs_setup,
        "hotspot_error": wifi.hotspot_error,
    }


@router.get("/api/wifi", dependencies=[Depends(require_session)])
async def get_wifi(request: Request):
    wifi = request.app.state.wifi
    if WIFI_BACKEND == "nmcli" and not wifi.connecting:
        wifi.status_cache = await asyncio.to_thread(wifi.status)
    return _wifi_info(request.app)


@router.post("/api/wifi/scan", dependencies=[Depends(require_session)])
async def scan_wifi(request: Request):
    wifi = request.app.state.wifi
    # while the setup network is on, the WiFi chip can't search: keep the list
    # found just before it opened
    if WIFI_BACKEND == "nmcli" and not wifi.connecting and not wifi.status_cache.get("hotspot"):
        await asyncio.to_thread(wifi.scan)
    return _wifi_info(request.app)


@router.post("/api/wifi/connect", dependencies=[Depends(require_session)])
async def connect_wifi(body: WifiConnectBody, request: Request):
    try:
        ssid, password = validate_wifi(body.ssid, body.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    wifi = request.app.state.wifi
    if wifi.connecting:
        raise HTTPException(status_code=409, detail="Ya se está conectando, espera un momento.")
    if WIFI_BACKEND == "nmcli":
        wifi.connecting = True

        async def later():
            # answer the phone first: joining the home WiFi turns off the setup network
            await asyncio.sleep(3)
            await asyncio.to_thread(wifi.connect, ssid, password)

        asyncio.get_running_loop().create_task(later())
    return {"ok": True, "ssid": ssid}


@router.get("/api/update", dependencies=[Depends(require_session)])
async def get_update(request: Request, check: bool = False):
    checker = request.app.state.updates
    if check:
        await checker.refresh(updates.repo_from_conf(TREX_CONF))
    current = _current_version()
    latest = checker.latest
    return {
        "current": current,
        "latest": latest,
        "available": bool(latest and updates.is_newer(latest["tag"], current)),
        "checked_at": checker.checked_at,
        "error": checker.error,
        "state": _update_state(),
    }


@router.post("/api/update", dependencies=[Depends(require_session)])
async def start_update(request: Request):
    try:
        tag = await begin_update(request.app)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"ok": True, "version": tag}


class TVSettingsBody(BaseModel):
    transition: str | None = None
    convert: bool | None = None
    normalize: bool | None = None
    # 4 digits asked on the TV for channels marked "con PIN"; "" turns it off
    channel_pin: str | None = None
    convert_when: str | None = None
    display: str | None = None
    volume_start: int | None = None
    volume_max: int | None = None
    daily_limit: int | None = None
    remote_access: str | None = None
    kids_pin: str | None = None
    auto_backup: bool | None = None
    auto_update: bool | None = None


@router.get("/api/tv-settings", dependencies=[Depends(require_session)])
async def get_tv_settings(request: Request):
    settings = tv_settings(panel_state(request))
    pin = str(_read_main_config().get("parental_controls_pin") or "")
    return {
        **settings,
        "channel_pin_set": len(pin) == 4,
        "kids_pin": "",  # never sent back
        "kids_pin_set": bool(settings.get("kids_pin")),
        "transitions": TRANSITIONS,
        "display_modes": DISPLAY_MODES,
        "remote_modes": REMOTE_ACCESS,
        "converting": request.app.state.converter.status(),
        "watched_today": await asyncio.to_thread(minutes_today, request.app, dt.datetime.now()),
    }


@router.put("/api/tv-settings", dependencies=[Depends(require_session)])
async def put_tv_settings(body: TVSettingsBody, request: Request):
    state = panel_state(request)
    settings = tv_settings(state)
    restart = False
    if body.transition is not None:
        if body.transition not in TRANSITIONS:
            raise HTTPException(status_code=400, detail="Efecto inválido.")
        if body.transition != settings["transition"] or not PLAYER_ENV.exists():
            write_player_env(body.transition)
            restart = True
        settings["transition"] = body.transition
    for key in ("convert", "normalize", "auto_backup", "auto_update"):
        value = getattr(body, key)
        if value is not None:
            settings[key] = value
    if body.convert_when is not None:
        if body.convert_when not in ("night", "always"):
            raise HTTPException(status_code=400, detail="Opción de conversión inválida.")
        settings["convert_when"] = body.convert_when
    if body.display is not None:
        if body.display not in DISPLAY_MODES:
            raise HTTPException(status_code=400, detail="Opción de pantalla inválida.")
        settings["display"] = body.display
    for key in ("volume_start", "volume_max"):
        value = getattr(body, key)
        if value is not None:
            if not 5 <= value <= 150:
                raise HTTPException(status_code=400, detail="El volumen debe estar entre 5 y 150 %.")
            settings[key] = int(value)
    if settings["volume_start"] > settings["volume_max"]:
        raise HTTPException(status_code=400, detail="El volumen al encender no puede ser mayor que el máximo.")
    if body.daily_limit is not None:
        if not 0 <= body.daily_limit <= 24 * 60:
            raise HTTPException(status_code=400, detail="Límite diario inválido.")
        settings["daily_limit"] = int(body.daily_limit)
    if body.remote_access is not None:
        if body.remote_access not in REMOTE_ACCESS:
            raise HTTPException(status_code=400, detail="Opción de control inválida.")
        settings["remote_access"] = body.remote_access
    if body.kids_pin:
        kids = body.kids_pin.strip()
        if not (4 <= len(kids) <= 8 and kids.isdigit()):
            raise HTTPException(status_code=400, detail="El PIN de niños debe tener de 4 a 8 números.")
        if state.check_pin(kids):
            raise HTTPException(status_code=400, detail="El PIN de niños debe ser distinto al de padres.")
        settings["kids_pin"] = hash_kids_pin(kids)
    if settings["remote_access"] == "kids" and not settings.get("kids_pin"):
        raise HTTPException(status_code=400, detail="Escribe el PIN de niños.")
    state.set("tv", settings)
    write_tv_env(settings)
    await apply_power(request.app)
    if body.channel_pin is not None:
        pin = body.channel_pin.strip()
        if pin and not (len(pin) == 4 and pin.isdigit()):
            raise HTTPException(status_code=400, detail="El PIN de canales debe tener 4 números.")
        conf = _read_main_config()
        if not conf.get("api_key"):
            raise HTTPException(status_code=409, detail="No se pudo leer la configuración de la tele.")
        if pin:
            conf["parental_controls_pin"] = pin
        else:
            conf.pop("parental_controls_pin", None)
        # FieldStation42 saves it and restarts the player by itself
        await _save_on_tv(fs42_client(request).request("PUT", "/manage/config", body={"config": conf}, timeout=30))
    elif restart:
        fs42_client(request).schedule_restart()
    return await get_tv_settings(request)


@router.get("/api/backup", dependencies=[Depends(require_session)])
async def download_backup(request: Request):
    data = await asyncio.to_thread(
        backup.build, _confs_dir(), FS42_DIR, panel_state(request), _current_version(), OSD_CONF
    )
    stamp = dt.datetime.now().strftime("%Y-%m-%d")
    return Response(
        data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="trexbites-respaldo-{stamp}.zip"'},
    )


@router.post("/api/backup", dependencies=[Depends(require_session)])
async def restore_backup(request: Request, file: UploadFile = File(...)):
    data = await file.read(backup.MAX_BACKUP_BYTES + 1)
    await file.close()
    try:
        restored = backup.read(data)
    except backup.BackupError as e:
        raise HTTPException(status_code=400, detail=str(e))
    client = fs42_client(request)
    current = {s["network_name"]: s for s in channels.load_stations(_confs_dir())}
    # a channel number taken by a channel that isn't in the backup would clash
    incoming = {s["network_name"] for s in restored["stations"]}
    for name, conf in current.items():
        clash = [s for s in restored["stations"] if s.get("channel_number") == conf.get("channel_number")]
        if name not in incoming and clash:
            await _save_on_tv(client.delete_station(name))
    for conf in restored["stations"]:
        if conf.get("network_type") == "guide":
            stations = channels.load_stations(_confs_dir())
            conf = {
                **_build_guide(
                    [s for s in stations if s["network_name"] != conf["network_name"]],
                    conf.get("channel_number", 1),
                    conf.get("messages"),
                ),
                "network_name": conf["network_name"],
            }
        if conf["network_name"] in current:
            await _save_on_tv(client.update_station(conf["network_name"], conf))
        else:
            await _save_on_tv(client.create_station(conf))
        if conf.get("network_type") in ("standard", "loop"):
            logo = restored["logos"].get(conf["network_name"])
            if not channels.is_channel(conf):
                continue  # an older backup: moved into the library below
            if logo and conf.get("default_logo"):
                folder = channels.logo_folder(conf, FS42_DIR)
                folder.mkdir(parents=True, exist_ok=True)
                (folder / conf["default_logo"]).write_bytes(logo[1])
            ensure_folders(conf)
            client.schedule_rebuild(conf["network_name"])
    if restored.get("library"):
        merged = restored["library"] + [
            c for c in library_tree() if c["tag"] not in {x["tag"] for x in restored["library"]}
        ]
        await asyncio.to_thread(library.save, FS42_DIR, merged)
    # backups from before the shared library
    await asyncio.to_thread(migrate.migrate, _confs_dir(), FS42_DIR)
    ensure_library()
    for conf in channels.load_stations(_confs_dir()):
        if channels.is_channel(conf):
            ensure_folders(conf)
            client.schedule_rebuild(conf["network_name"])
    state = panel_state(request)
    for key, value in restored["settings"].items():
        state.set(key, value)
    if restored["osd"]:
        try:
            OSD_CONF.parent.mkdir(parents=True, exist_ok=True)
            OSD_CONF.write_bytes(restored["osd"])
        except OSError:
            pass
    write_player_env(tv_settings(state)["transition"])
    client.schedule_restart()
    return {"ok": True, "channels": len(restored["stations"])}


@router.get("/api/backups", dependencies=[Depends(require_session)])
async def auto_backups():
    """The weekly automatic backups kept on the TV."""
    return {"backups": list_auto_backups()}


@router.get("/api/backups/{name}", dependencies=[Depends(require_session)])
async def download_auto_backup(name: str):
    if name not in {b["name"] for b in list_auto_backups()}:
        raise HTTPException(status_code=404, detail="Ese respaldo no existe.")
    return FileResponse(AUTO_BACKUP_DIR / name, media_type="application/zip", filename=name)

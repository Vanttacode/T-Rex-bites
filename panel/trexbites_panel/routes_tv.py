"""The TV itself: phone remote sign-in, messages on screen, sleep timer,
"what's on", and Ajustes → Estado de la tele (diagnostics, repair, report)."""

import platform

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()
STARTED = dt.datetime.now()
UPDATE_LOG = Path("/var/log/trexbites-update.log")
DISPLAY_STATE = STATE_DIR / "display.json"


# ---------- phone remote sign-in ----------


class RemotePin(BaseModel):
    pin: str = ""


@router.get("/api/remote-session")
async def remote_session(request: Request):
    settings = tv_settings(panel_state(request))
    return {"role": remote_role(request), "mode": settings.get("remote_access")}


@router.post("/api/remote-login")
async def remote_login(body: RemotePin, request: Request):
    """The parents' PIN opens everything; the kids' PIN (if turned on) only the remote."""
    ip = _client_ip(request)
    if _login_blocked(ip):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espera 5 minutos.")
    state = panel_state(request)
    settings = tv_settings(state)
    if state.check_pin(body.pin):
        _login_failures.pop(ip, None)
        response = JSONResponse({"ok": True, "role": "parent"})
        set_session_cookie(response, state)
        return response
    if settings.get("remote_access") == "kids" and check_kids_pin(settings, body.pin):
        _login_failures.pop(ip, None)
        response = JSONResponse({"ok": True, "role": "kids"})
        response.set_cookie(REMOTE_COOKIE, remote_token(state), max_age=SESSION_MAX_AGE, httponly=True,
                            samesite="strict", path="/")
        return response
    _login_failures[ip].append(time.monotonic())
    raise HTTPException(status_code=401, detail="PIN incorrecto.")


# ---------- on the screen ----------


class MessageBody(BaseModel):
    text: str


@router.post("/api/message", dependencies=[Depends(require_session)])
async def send_message(body: MessageBody, request: Request):
    """A message across the bottom of the TV, like a news ticker ("¡A comer! 🍝")."""
    text = " ".join(body.text.split())[:120]
    if not text:
        raise HTTPException(status_code=400, detail="Escribe un mensaje.")
    try:
        await fs42_client(request).request(
            "POST", "/player/ticker", body={"message": text, "header": "Mensaje", "iterations": 3})
    except FS42Error as e:
        raise HTTPException(status_code=502, detail=str(e))
    log_event("info", f"Mensaje enviado a la tele: {text}")
    return {"ok": True}


class TimerBody(BaseModel):
    # minutes until the TV goes to sleep; 0 cancels
    minutes: int


@router.post("/api/sleep-timer", dependencies=[Depends(require_session)])
async def sleep_timer(body: TimerBody, request: Request):
    state = panel_state(request)
    if body.minutes <= 0:
        state.set("sleep_timer", None)
    elif body.minutes > 6 * 60:
        raise HTTPException(status_code=400, detail="El temporizador puede ser de hasta 6 horas.")
    else:
        until = dt.datetime.now() + dt.timedelta(minutes=body.minutes)
        state.set("sleep_timer", until.timestamp())
        log_event("info", f"Temporizador: la tele se apaga a las {until:%H:%M}.")
    return {"power": await apply_power(request.app)}


@router.get("/api/now-next", dependencies=[Depends(require_remote)])
async def now_next():
    """What every channel shows now and next (for the phone)."""
    now = dt.datetime.now()
    result = []
    for conf in channels.load_stations(FS42_DIR / "confs"):
        if not channels.is_channel(conf):
            continue
        items = await asyncio.to_thread(watch.now_next, FS42_DIR, conf["network_name"], now)
        result.append({"name": conf["network_name"], "long_name": conf.get("network_long_name") or conf["network_name"],
                       "number": conf.get("channel_number"), **items})
    result.sort(key=lambda c: c["number"] or 0)
    return {"channels": result}


# ---------- Estado de la tele ----------


def _run(cmd, timeout=5, user=False):
    env = None
    if user:
        uid = os.getuid()
        env = dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{uid}", DBUS_SESSION_BUS_ADDRESS=f"unix:path=/run/user/{uid}/bus")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return -1, str(e)


def _engine_log(lines=40):
    if POWER_BACKEND != "systemd":
        return []
    code, out = _run(["journalctl", "--user", "-u", "fs42.service", "-n", str(lines), "--no-pager", "-o", "short-iso"],
                     timeout=8, user=True)
    return out.strip().splitlines()[-lines:] if code == 0 else []


def _control_name():
    if POWER_BACKEND != "systemd":
        return {"service": "no disponible", "resolves": None}
    code, out = _run(["systemctl", "is-active", "trexbites-control-name.service"])
    found, addr = _run(["avahi-resolve", "-4", "-n", REMOTE_HOST], timeout=4)
    return {"service": out.strip() or "desconocido", "resolves": found == 0 and bool(addr.strip()),
            "address": addr.split()[-1] if found == 0 and addr.strip() else None}


def _schedule_end(name):
    import sqlite3
    path = watch.db_path(FS42_DIR)
    if not path.is_file():
        return None
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            row = con.execute("SELECT MAX(end_time) FROM liquid_blocks WHERE station = ?", (name,)).fetchone()
        finally:
            con.close()
        return str(row[0])[:16] if row and row[0] else None
    except sqlite3.Error:
        return None


async def collect_diagnostics(app_):
    client = app_.state.fs42
    try:
        player = await client.status()
        engine = {"online": "error" not in player, "player": player}
    except FS42Error as e:
        engine = {"online": False, "error": str(e), "player": {}}
    now = dt.datetime.now()
    chans = []
    for conf in channels.load_stations(FS42_DIR / "confs"):
        if not channels.is_channel(conf):
            continue
        name = conf["network_name"]
        playing = await asyncio.to_thread(watch.now_playing, FS42_DIR, name, now)
        file_ok = None
        if playing and playing.get("path"):
            file_ok = watch.resolve_media(FS42_DIR, playing["path"], media_roots()) is not None
        end = await asyncio.to_thread(_schedule_end, name)
        rebuild = client.rebuilds.get(name, {})
        problem = None
        if rebuild.get("status") == "error":
            problem = f"No se pudo armar la programación: {rebuild.get('detail', '')[-200:]}"
        elif end is None:
            problem = "No tiene programación armada."
        elif end < now.isoformat(sep=" ")[:16]:
            problem = "Su programación ya terminó."
        elif file_ok is False:
            problem = "El video que debería estar dando ya no existe."
        chans.append({"name": name, "long_name": conf.get("network_long_name") or name,
                      "number": conf.get("channel_number"), "now": playing.get("title") if playing else None,
                      "schedule_until": end, "refresh": rebuild.get("status"), "problem": problem})
    try:
        display = json.loads(DISPLAY_STATE.read_text())
    except (OSError, ValueError):
        display = None
    usage = shutil.disk_usage(media_root())
    wifi = app_.state.wifi.status_cache
    return {
        "time": now.isoformat(timespec="seconds"),
        "version": _current_version(),
        "panel_started": STARTED.isoformat(timespec="seconds"),
        "system": platform.platform(),
        "engine": engine,
        "watchdog": app_.state.watchdog,
        "power": app_.state.power,
        "channels": chans,
        "converting": app_.state.converter.status(),
        "disk": {"total": usage.total, "free": usage.free},
        "display": display,
        "control_name": await asyncio.to_thread(_control_name),
        "wifi": {k: wifi.get(k) for k in ("connected", "ssid", "ip", "hotspot") if k in wifi},
        "events": list(EVENTS)[:40],
    }


@router.get("/api/diagnostics", dependencies=[Depends(require_session)])
async def diagnostics(request: Request):
    return await collect_diagnostics(request.app)


@router.post("/api/repair", dependencies=[Depends(require_session)])
async def repair(request: Request):
    """Rescan every channel and rebuild after the current program, then restart the TV."""
    client = fs42_client(request)
    names = [c["network_name"] for c in channels.load_stations(FS42_DIR / "confs") if channels.is_channel(c)]
    for conf in channels.load_stations(FS42_DIR / "confs"):
        if channels.is_channel(conf):
            ensure_folders(conf)
    ensure_library()
    for name in names:
        client.schedule_rebuild(name, restart=True, delay=0)
    request.app.state.watchdog["failures"] = 0
    log_event("info", f"Reparación pedida desde el panel: {len(names)} canales.")
    return {"ok": True, "channels": len(names)}


@router.get("/api/diagnostics/report", dependencies=[Depends(require_session)])
async def report(request: Request):
    """Everything in one text file, to send when something fails."""
    data = await collect_diagnostics(request.app)
    lines = ["Informe de T-Rex Bites", "=" * 40, json.dumps(data, indent=2, ensure_ascii=False, default=str), ""]
    lines += ["Registro del motor de la tele (fs42)", "-" * 40, *await asyncio.to_thread(_engine_log, 80), ""]
    if POWER_BACKEND == "systemd":
        code, out = await asyncio.to_thread(_run, ["/opt/trexbites/bin/trexbites-audio", "status"], 10, True)
        lines += ["Sonido (tarjetas y salidas)", "-" * 40, out.strip(), ""]
    try:
        lines += ["Última actualización", "-" * 40, *UPDATE_LOG.read_text(errors="replace").splitlines()[-60:]]
    except OSError:
        pass
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M")
    return Response("\n".join(lines), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="trexbites-informe-{stamp}.txt"'})

"""Channels: create, edit, schedule, logo and the guide channel."""

import json

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()


class NewChannelBody(BaseModel):
    long_name: str
    number: int
    # "schedule": blocks by hour (timeline editor); "allday": the same content all day
    kind: str = "schedule"
    tags: list[str] = []
    mode: str = "random"


class EditChannelBody(BaseModel):
    long_name: str
    number: int
    # {"enabled": bool, "strategy": "end"|"standard"|"center", "duration": seconds}
    ads: dict | None = None
    # {"show": bool, "permanent": bool}
    logo: dict | None = None
    # commercial pautas: existing as {"tag", "label"}, new ones as plain labels
    pautas: list[str | dict[str, str]] | None = None
    # ask for the channel PIN on the TV before showing this channel
    parental: bool | None = None
    # all-day channels: {"tags": [...], "mode": "random"|"order"}
    allday: dict | None = None
    # start each block with "A continuación" and bits of its program
    next_up: bool | None = None


class ScheduleBody(BaseModel):
    # {"monday": [{"start": 7, "end": 10, "kind": "show", "tags": [...], ...}], ...}
    blocks: dict[str, list[dict]]


class DuplicateBody(BaseModel):
    long_name: str
    number: int


@router.post("/api/channels", dependencies=[Depends(require_session)])
async def create_channel(body: NewChannelBody, request: Request):
    try:
        channels.check_room(channels.load_stations(_confs_dir()), channel_limit())
        conf = channels.new_station_conf(
            channels.load_stations(_confs_dir()),
            body.long_name,
            body.number,
            body.kind,
            body.tags,
            library_tags(),
            body.mode,
            FS42_DIR,
        )
    except channels.ChannelError as e:
        raise _channel_error(e)
    # folders first: FieldStation42 skips a channel whose folders don't exist yet
    ensure_folders(conf)
    ensure_library()
    await _save_on_tv(fs42_client(request).create_station(conf))
    fs42_client(request).schedule_rebuild(conf["network_name"], restart=True, delay=2)
    return {"ok": True, "name": conf["network_name"]}


@router.put("/api/channels/{name}", dependencies=[Depends(require_session)])
async def edit_channel(name: str, body: EditChannelBody, request: Request):
    editable_station(name)
    try:
        old = channels.find_station(_confs_dir(), name)
        conf = channels.update_station_conf(
            old,
            channels.load_stations(_confs_dir()),
            body.long_name,
            body.number,
            body.ads,
            body.logo,
            body.pautas,
            body.parental,
            body.allday,
            library_tags(),
            next_up=body.next_up,
        )
    except channels.ChannelError as e:
        raise _channel_error(e)
    ensure_folders(conf)
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    # the player and the on-screen logo only read channel settings when they start
    watched = (
        "network_name",
        "channel_number",
        "network_long_name",
        "commercial_free",
        "break_strategy",
        "break_duration",
        "show_logo",
        "logo_permanent",
        "parental_controls",
    )
    restart = any(old.get(key) != conf.get(key) for key in watched)
    # a new name is saved under the old one (FieldStation42 renames it)
    fs42_client(request).schedule_rebuild(conf["network_name"], restart=restart, delay=3)
    next_up_refresh(request.app, [conf["network_name"]])
    return {"ok": True, "name": conf["network_name"]}


@router.delete("/api/channels/{name}", dependencies=[Depends(require_session)])
async def delete_channel(name: str, request: Request):
    editable_station(name)
    try:
        channels.find_station(_confs_dir(), name)
    except channels.ChannelError as e:
        raise HTTPException(status_code=404, detail=str(e))
    # the library videos stay; so do the channel's own folders (commercials, logo)
    await _save_on_tv(fs42_client(request).delete_station(name))
    fs42_client(request).schedule_restart()
    return {"ok": True}


@router.put("/api/channels/{name}/schedule", dependencies=[Depends(require_session)])
async def save_schedule(name: str, body: ScheduleBody, request: Request):
    editable_station(name)
    try:
        conf = channels.set_blocks(channels.find_station(_confs_dir(), name), body.blocks, library_tags())
    except channels.ChannelError as e:
        raise _channel_error(e)
    ensure_folders(conf)
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    fs42_client(request).schedule_rebuild(name, delay=3)
    next_up_refresh(request.app, [conf["network_name"]])
    return {"ok": True}


@router.post("/api/channels/{name}/duplicate", dependencies=[Depends(require_session)])
async def duplicate_channel(name: str, body: DuplicateBody, request: Request):
    editable_station(name)
    try:
        channels.check_room(channels.load_stations(_confs_dir()), channel_limit())
        source = channels.find_station(_confs_dir(), name)
        conf = channels.duplicate_station_conf(
            source, channels.load_stations(_confs_dir()), body.long_name, body.number, FS42_DIR
        )
    except channels.ChannelError as e:
        raise _channel_error(e)
    # the copy gets the same commercials, cortinillas, fixed videos and logo
    # (hard links: no extra disk space)
    src = library.root(FS42_DIR) / channels.channel_dir(source)
    dest = library.root(FS42_DIR) / channels.channel_dir(conf)
    if src.is_dir() and not dest.exists():

        def link(a, b):
            try:
                os.link(a, b)
            except OSError:
                shutil.copy2(a, b)

        shutil.copytree(src, dest, copy_function=link)
    ensure_folders(conf)
    await _save_on_tv(fs42_client(request).create_station(conf))
    fs42_client(request).schedule_rebuild(conf["network_name"], restart=True, delay=2)
    return {"ok": True, "name": conf["network_name"]}


@router.get("/api/channels/{name}/logo", dependencies=[Depends(require_remote)])
async def get_logo(name: str):
    path = channels.logo_file(_logo_conf(name), FS42_DIR)
    if path is None:
        path = STATIC_DIR / "logo-trexbites.png"  # the T-Rex Bites logo shown by default
    return FileResponse(path, headers={"Cache-Control": "no-cache"})


@router.post("/api/channels/{name}/logo", dependencies=[Depends(require_session)])
async def upload_logo(name: str, request: Request, file: UploadFile = File(...)):
    conf = editable_station(name)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in channels.LOGO_EXTENSIONS:
        raise HTTPException(status_code=400, detail="El logo debe ser una imagen PNG, JPG o GIF.")
    data = await file.read(MAX_LOGO_BYTES + 1)
    await file.close()
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=400, detail="La imagen es muy pesada (máximo 5 MB).")
    await _store_logo(request, name, conf, data, suffix)
    return {"ok": True}


async def _store_logo(request, name, conf, data, suffix):
    folder = channels.logo_folder(conf, FS42_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("logo.*"):
        old.unlink()
    filename = f"logo{suffix}"
    (folder / filename).write_bytes(data)
    channels.set_logo(conf, None, filename)
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    fs42_client(request).schedule_restart()


STICKERS_DIR = STATIC_DIR / "stickers"


class StickerBody(BaseModel):
    sticker: str


@router.post("/api/channels/{name}/logo/sticker", dependencies=[Depends(require_session)])
async def sticker_logo(name: str, body: StickerBody, request: Request):
    """A ready-made T-Rex Bites sticker as the channel's logo."""
    conf = editable_station(name)
    known = {s["id"] for s in json.loads((STICKERS_DIR / "stickers.json").read_text(encoding="utf-8"))}
    if body.sticker not in known:
        raise HTTPException(status_code=400, detail="Ese dibujo no existe.")
    await _store_logo(request, name, conf, (STICKERS_DIR / f"{body.sticker}.png").read_bytes(), ".png")
    return {"ok": True}


@router.delete("/api/channels/{name}/logo", dependencies=[Depends(require_session)])
async def delete_logo(name: str, request: Request):
    conf = editable_station(name)
    for old in channels.logo_folder(conf, FS42_DIR).glob("logo.*"):
        old.unlink()
    channels.set_logo(conf, None, "")
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    fs42_client(request).schedule_restart()
    return {"ok": True}


class GuideBody(BaseModel):
    enabled: bool
    number: int | None = None
    messages: list[str] | None = None


@router.get("/api/guide", dependencies=[Depends(require_session)])
async def get_guide():
    guide = channels.find_guide(channels.load_stations(_confs_dir()))
    return {
        "enabled": guide is not None,
        "number": guide.get("channel_number") if guide else None,
        "messages": guide.get("messages") if guide else None,
        "music": _guide_music(),
    }


@router.put("/api/guide", dependencies=[Depends(require_session)])
async def put_guide(body: GuideBody, request: Request):
    stations = channels.load_stations(_confs_dir())
    guide = channels.find_guide(stations)
    client = fs42_client(request)
    if not body.enabled:
        if guide:
            await _save_on_tv(client.delete_station(guide["network_name"]))
            client.schedule_restart()
        return await get_guide()
    try:
        conf = _build_guide(
            stations,
            body.number if body.number is not None else 1,
            body.messages if body.messages is not None else (guide or {}).get("messages"),
        )
    except channels.ChannelError as e:
        raise _channel_error(e)
    if guide:
        await _save_on_tv(client.update_station(guide["network_name"], conf))
    else:
        await _save_on_tv(client.create_station(conf))
    client.schedule_restart()
    return await get_guide()


@router.post("/api/guide/music", dependencies=[Depends(require_session)])
async def upload_guide_music(request: Request, file: UploadFile = File(...)):
    name = _UNSAFE_CHARS.sub("_", Path(file.filename or "").name).strip().strip(".")
    if not name or Path(name).suffix.lower() not in AUDIO_EXTENSIONS:
        raise HTTPException(status_code=400, detail="La música de la guía debe ser un archivo MP3.")
    folder = _guide_music_folder()
    folder.mkdir(parents=True, exist_ok=True)
    target = unique_path(folder, name)
    with open(target, "wb") as out:
        shutil.copyfileobj(file.file, out, length=1024 * 1024)
    await file.close()
    await _refresh_guide(request)
    return {"ok": True, "music": _guide_music()}


@router.post("/api/guide/music/delete", dependencies=[Depends(require_session)])
async def delete_guide_music(body: dict, request: Request):
    name = str(body.get("name", ""))
    if name not in {m["name"] for m in _guide_music()}:
        raise HTTPException(status_code=404, detail="Esa canción no existe.")
    (_guide_music_folder() / name).unlink()
    await _refresh_guide(request)
    return {"ok": True, "music": _guide_music()}


class SpecialsBody(BaseModel):
    specials: list[dict]


@router.put("/api/channels/{name}/specials", dependencies=[Depends(require_session)])
async def save_specials(name: str, body: SpecialsBody, request: Request):
    """Holidays, birthdays, vacations: those dates use another weekday's schedule."""
    editable_station(name)
    try:
        conf = channels.find_station(_confs_dir(), name)
        channels.set_specials(conf, body.specials)
    except channels.ChannelError as e:
        raise _channel_error(e)
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    fs42_client(request).schedule_rebuild(name, delay=3)
    return {"ok": True, "specials": channels.specials(conf)}


class TemplatesBody(BaseModel):
    templates: dict[str, dict[str, list[dict]]]


@router.get("/api/channels/{name}/templates", dependencies=[Depends(require_session)])
async def get_templates(name: str):
    try:
        return {"templates": channels.templates(channels.find_station(_confs_dir(), name))}
    except channels.ChannelError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/api/channels/{name}/templates", dependencies=[Depends(require_session)])
async def save_templates(name: str, body: TemplatesBody, request: Request):
    """Saved weeks ("Semana de colegio", "Vacaciones") to apply with one click."""
    editable_station(name)
    try:
        conf = channels.find_station(_confs_dir(), name)
        channels.set_templates(conf, body.templates, library_tags())
    except channels.ChannelError as e:
        raise _channel_error(e)
    await _save_on_tv(fs42_client(request).update_station(name, conf))
    return {"ok": True, "templates": channels.templates(conf)}


@router.get("/api/trexbites-tv", dependencies=[Depends(require_session)])
async def trexbites_tv_status(request: Request):
    """T-REX BITES TV: which week it has and when it last checked."""
    return {**request.app.state.tvfeed.status(), "limit": channel_limit()}


@router.post("/api/trexbites-tv/sync", dependencies=[Depends(require_session)])
async def trexbites_tv_sync(request: Request):
    """Look for this week's programming now instead of waiting for the night."""
    app_ = request.app
    feed = app_.state.tvfeed
    if TV_FEED_BACKEND == "none":
        raise HTTPException(status_code=400, detail="La actualización de T-REX BITES TV está desactivada.")
    if feed.running:
        return {"ok": True, "message": "Ya se está actualizando."}

    async def run():
        msg = await feed.sync(lambda week, tags: save_trexbites_tv(app_, week, tags))
        log_event("ok" if feed.state().get("status") == "ok" else "warn", msg)
    asyncio.create_task(run())
    return {"ok": True, "message": "Buscando la programación de esta semana…"}

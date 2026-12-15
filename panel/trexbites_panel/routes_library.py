"""Library and uploads: videos, categories and programs, USB sticks."""

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()


@router.get("/api/channels", dependencies=[Depends(require_session)])
async def get_channels(request: Request):
    info = request.app.state.media
    result = []
    for channel in all_channels():
        folders = [
            {"tag": f["tag"], "label": f["label"], "videos": list_videos(Path(f["path"]), info)}
            for f in channel["folders"]
        ]
        result.append({**{k: v for k, v in channel.items() if k != "folders"}, "folders": folders})
    tree = library_tree()
    lib_folders = [
        {"tag": tag, "label": label, "videos": list_videos(library.folder(FS42_DIR, tag), info)}
        for tag, label in library.content_tags(tree)
    ]
    rebuilds = request.app.state.fs42.rebuilds
    problems = {
        name: r["detail"][-300:]
        for name, r in rebuilds.items()
        if r.get("status") == "error" and not name.startswith("_")
    }
    return {
        "channels": result,
        "library": {
            "categories": tree,
            "content": [{"tag": t, "label": l} for t, l in library.content_tags(tree)],
            "folders": lib_folders,
        },
        "problems": problems,
        "when": {"parts": channels.WHEN_PARTS, "days": channels.WHEN_DAYS, "months": channels.WHEN_MONTHS},
        "converting": request.app.state.converter.status(),
    }


@router.get("/api/disk", dependencies=[Depends(require_session)])
async def disk():
    usage = shutil.disk_usage(media_root())
    return {"total": usage.total, "used": usage.used, "free": usage.free}


@router.post("/api/upload", dependencies=[Depends(require_session)])
async def upload(
    request: Request,
    channel: str = Form(""),
    tag: str = Form(""),
    when_part: str = Form(""),
    when_day: str = Form(""),
    when_month: str = Form(""),
    file: UploadFile = File(...),
):
    ch, folder = find_folder(channel or None, tag)
    name = safe_filename(file.filename)
    base_folder = folder
    folder = folder / when_subfolder(when_part, when_day, when_month)
    folder.mkdir(parents=True, exist_ok=True)

    size = file.size or 0
    if size and shutil.disk_usage(folder).free - size < DISK_RESERVE_BYTES:
        raise HTTPException(status_code=507, detail="No queda espacio en el disco de la tele.")

    target = unique_path(folder, name)
    partial = target.with_name(target.name + ".subiendo")
    try:
        with open(partial, "wb") as out:
            shutil.copyfileobj(file.file, out, length=4 * 1024 * 1024)
        os.replace(partial, target)
    except OSError:
        partial.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="No se pudo guardar el video.")
    finally:
        await file.close()

    # the first real video replaces the sample clip
    if target.name != PLACEHOLDER_NAME:
        after_new_video(base_folder)
    queue_conversion(request.app, target)
    rebuild_for(fs42_client(request), ch, tag)
    return {"ok": True, "name": target.name}


# ---------- uploads in pieces: a dropped WiFi doesn't lose a big video ----------

UPLOADS_DIR = MEDIA_DIR / ".uploads"
MAX_CHUNK = 32 * 1024 * 1024
UPLOAD_MAX_AGE = 3 * 86400


class UploadStart(BaseModel):
    channel: str | None = None
    tag: str | None = None
    name: str
    size: int
    # the same file picked again (name, size, date) continues where it stopped
    fingerprint: str
    when_part: str = ""
    when_day: str = ""
    when_month: str = ""


def _upload_paths(upload_id):
    if not re.fullmatch(r"[0-9a-f]{20}", upload_id):
        raise HTTPException(status_code=404, detail="Esa subida no existe.")
    return UPLOADS_DIR / f"{upload_id}.part", UPLOADS_DIR / f"{upload_id}.json"


def _clean_old_uploads():
    if not UPLOADS_DIR.is_dir():
        return
    limit = time.time() - UPLOAD_MAX_AGE
    for path in UPLOADS_DIR.glob("*"):
        try:
            if path.suffix in (".part", ".json") and path.stat().st_mtime < limit:
                path.unlink()
        except OSError:
            pass


@router.post("/api/upload/start", dependencies=[Depends(require_session)])
async def upload_start(body: UploadStart):
    find_folder(body.channel or None, body.tag)  # the destination must exist
    safe_filename(body.name)
    when_subfolder(body.when_part, body.when_day, body.when_month)
    if body.size <= 0:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(UPLOADS_DIR).free - body.size < DISK_RESERVE_BYTES:
        raise HTTPException(status_code=507, detail="No queda espacio en el disco de la tele.")
    _clean_old_uploads()
    key = f"{body.fingerprint}|{body.channel}|{body.tag}|{body.when_part}|{body.when_day}|{body.when_month}"
    upload_id = hashlib.sha1(key.encode()).hexdigest()[:20]
    part, meta = _upload_paths(upload_id)
    if not meta.exists():
        meta.write_text(json.dumps(body.model_dump()))
    offset = part.stat().st_size if part.exists() else 0
    return {"id": upload_id, "offset": offset}


@router.put("/api/upload/{upload_id}", dependencies=[Depends(require_session)])
async def upload_chunk(upload_id: str, offset: int, request: Request):
    part, meta = _upload_paths(upload_id)
    if not meta.exists():
        raise HTTPException(status_code=404, detail="Esa subida no existe.")
    size = json.loads(meta.read_text())["size"]
    have = part.stat().st_size if part.exists() else 0
    if offset != have:
        # the phone resends a piece the TV already has (or skipped one): tell it where to go on
        return JSONResponse({"offset": have}, status_code=409)
    written = 0
    with open(part, "ab") as out:
        async for data in request.stream():
            written += len(data)
            if written > MAX_CHUNK or have + written > size:
                out.truncate(have)
                raise HTTPException(status_code=400, detail="Pedazo inválido.")
            out.write(data)
    return {"offset": have + written}


@router.post("/api/upload/{upload_id}/finish", dependencies=[Depends(require_session)])
async def upload_finish(upload_id: str, request: Request):
    part, meta = _upload_paths(upload_id)
    if not meta.exists() or not part.exists():
        raise HTTPException(status_code=404, detail="Esa subida no existe.")
    info = UploadStart(**json.loads(meta.read_text()))
    if part.stat().st_size != info.size:
        raise HTTPException(status_code=409, detail="Todavía faltan pedazos del video.")
    ch, base_folder = find_folder(info.channel or None, info.tag)
    folder = base_folder / when_subfolder(info.when_part, info.when_day, info.when_month)
    folder.mkdir(parents=True, exist_ok=True)
    target = unique_path(folder, safe_filename(info.name))
    try:
        os.replace(part, target)
    except OSError:
        shutil.move(str(part), str(target))
    meta.unlink(missing_ok=True)
    if target.name != PLACEHOLDER_NAME:
        after_new_video(base_folder)
    queue_conversion(request.app, target)
    rebuild_for(fs42_client(request), ch, info.tag)
    return {"ok": True, "name": target.name}


# ---------- renaming and ordering ----------

EPISODE_PREFIX = re.compile(r"^\s*\d{1,3}\s*[-_.)]?\s*")


class RenameBody(BaseModel):
    channel: str | None = None
    tag: str | None = None
    name: str
    new_name: str


@router.post("/api/library/rename", dependencies=[Depends(require_session)])
async def rename_video(body: RenameBody, request: Request):
    """A nicer name: it is what the guide and "Ahora:" show."""
    ch, folder = find_folder(body.channel, body.tag)
    path = listed_video(folder, body.name)
    stem = _UNSAFE_CHARS.sub("_", " ".join(body.new_name.split())).strip().strip(".")
    if not stem:
        raise HTTPException(status_code=400, detail="Escribe un nombre.")
    target = path.with_name(stem[:180] + path.suffix)
    if target == path:
        return {"ok": True, "name": body.name}
    if target.exists():
        raise HTTPException(status_code=409, detail="Ya hay un video con ese nombre aquí.")
    os.replace(path, target)
    rebuild_for(fs42_client(request), ch, body.tag)
    return {"ok": True, "name": target.name}


class ReorderBody(BaseModel):
    channel: str | None = None
    tag: str
    names: list[str]


@router.post("/api/library/reorder", dependencies=[Depends(require_session)])
async def reorder_videos(body: ReorderBody, request: Request):
    """Episodes in this order: renamed 01 - …, 02 - …, which "capítulos en orden" follows."""
    ch, folder = find_folder(body.channel, body.tag)
    paths = [listed_video(folder, n) for n in body.names]
    if len({p.parent for p in paths}) > 1:
        raise HTTPException(status_code=400, detail="Solo se ordenan videos de la misma carpeta.")
    width = max(2, len(str(len(paths))))
    # two steps, so "02" can become "01" without clashing
    temp = []
    for i, path in enumerate(paths):
        t = path.with_name(f".orden-{i}{path.suffix}")
        os.replace(path, t)
        temp.append((t, path))
    names = []
    for i, (t, original) in enumerate(temp, 1):
        clean = EPISODE_PREFIX.sub("", original.stem) or original.stem
        target = unique_path(original.parent, f"{i:0{width}d} - {clean}{original.suffix}")
        os.replace(t, target)
        names.append(target.name)
    rebuild_for(fs42_client(request), ch, body.tag)
    return {"ok": True, "names": names}


class DeleteBody(BaseModel):
    channel: str | None = None
    tag: str | None = None
    name: str


@router.post("/api/library/delete", dependencies=[Depends(require_session)])
async def delete_video(body: DeleteBody, request: Request):
    ch, folder = find_folder(body.channel, body.tag)
    path = listed_video(folder, body.name)
    path.unlink()
    fill_if_empty(folder, body.tag or None)
    rebuild_for(fs42_client(request), ch, body.tag)
    return {"ok": True}


class LibraryBody(BaseModel):
    # existing as {"tag", "label", "programs": [...]}, new ones as plain labels
    categories: list[str | dict]


@router.put("/api/library", dependencies=[Depends(require_session)])
async def put_library(body: LibraryBody, request: Request):
    old = library_tree()
    try:
        tree = library.clean_tree(body.categories, old)
    except library.LibraryError as e:
        raise HTTPException(status_code=400, detail=str(e))
    removed = library.removed_tags(old, tree)
    for tag in removed:
        users = channels.channels_using(_confs_dir(), tag)
        exact = [
            c
            for c in channels.load_stations(_confs_dir())
            if channels.is_channel(c) and any(u == tag or u.startswith(tag + "/") for u in channels.schedule_tags(c))
        ]
        if exact:
            name = exact[0].get("network_long_name") or exact[0]["network_name"]
            raise HTTPException(
                status_code=400,
                detail=f"\"{library.label_of(old, tag)}\" lo usa el canal " f"{name}. Quítalo primero de ese canal.",
            )
        del users
        folder = library.folder(FS42_DIR, tag)
        real = [v for v in list_videos(folder) if not v["placeholder"]]
        if real:
            raise HTTPException(
                status_code=400,
                detail=f"\"{library.label_of(old, tag)}\" todavía tiene "
                f"{len(real)} videos. Muévelos o bórralos primero.",
            )
    for tag in sorted(removed, key=lambda t: -t.count("/")):
        folder = library.folder(FS42_DIR, tag)
        remove_placeholder(folder)
        try:
            folder.rmdir()
        except OSError:
            pass
    await asyncio.to_thread(library.save, FS42_DIR, tree)
    ensure_library()
    return {"ok": True, "categories": tree}


class VideoRef(BaseModel):
    channel: str | None = None
    tag: str | None = None
    name: str


class ManyBody(BaseModel):
    items: list[VideoRef]
    to_channel: str | None = None
    to_tag: str | None = None


@router.post("/api/library/move-many", dependencies=[Depends(require_session)])
async def move_many(body: ManyBody, request: Request):
    to_ch, to_folder = find_folder(body.to_channel, body.to_tag)
    client = fs42_client(request)
    moved = 0
    sources = set()
    for item in body.items:
        ch, folder = find_folder(item.channel, item.tag)
        path = listed_video(folder, item.name)
        if path.name in SAMPLE_NAMES or folder == to_folder:
            continue
        to_folder.mkdir(parents=True, exist_ok=True)
        os.replace(path, unique_path(to_folder, path.name))
        sources.add((item.channel or "", item.tag or ""))
        moved += 1
    if moved:
        after_new_video(to_folder)
        for channel_name, tag in sources:
            ch, folder = find_folder(channel_name, tag)
            fill_if_empty(folder, tag or None)
            rebuild_for(client, ch, tag)
        rebuild_for(client, to_ch, body.to_tag)
    return {"ok": True, "moved": moved}


@router.post("/api/library/delete-many", dependencies=[Depends(require_session)])
async def delete_many(body: ManyBody, request: Request):
    client = fs42_client(request)
    deleted = 0
    touched = set()
    for item in body.items:
        ch, folder = find_folder(item.channel, item.tag)
        listed_video(folder, item.name).unlink()
        touched.add((item.channel or "", item.tag or ""))
        deleted += 1
    for channel_name, tag in touched:
        ch, folder = find_folder(channel_name, tag)
        fill_if_empty(folder, tag or None)
        rebuild_for(client, ch, tag)
    return {"ok": True, "deleted": deleted}


@router.post("/api/library/probe", dependencies=[Depends(require_session)])
async def probe_folder(request: Request, body: dict):
    """Durations for a folder's videos (measured the first time, then cached)."""
    _, folder = find_folder(body.get("channel") or None, body.get("tag"))
    info = request.app.state.media

    def run():
        out = {}
        files = _video_files(folder)
        names = [rel for rel, _, _ in files]
        for rel, path, _ in files[:60]:
            probe = info.probe(path)
            out[rel] = probe.get("duration") if probe else None
        # same size and same length in this channel: most likely the same video twice
        return out, names

    durations, _ = await asyncio.to_thread(run)
    return {"durations": durations}


@router.get("/api/library/thumb", dependencies=[Depends(require_session)])
async def thumbnail(request: Request, name: str, channel: str = "", tag: str = ""):
    _, folder = find_folder(channel or None, tag)
    path = listed_video(folder, name)
    info = request.app.state.media.cached(path) or {}
    thumb = await asyncio.to_thread(request.app.state.thumbs.get, path, info.get("duration"))
    if thumb is None:
        return FileResponse(STATIC_DIR / "icon-192.png", headers={"Cache-Control": "max-age=300"})
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@router.post("/api/library/move", dependencies=[Depends(require_session)])
async def move_video(body: dict, request: Request):
    """One video (the older single-move call): same as move-many."""
    many = ManyBody(
        items=[VideoRef(channel=body.get("channel"), tag=body.get("tag"), name=str(body.get("name", "")))],
        to_channel=body.get("to_channel"),
        to_tag=body.get("to_tag"),
    )
    return await move_many(many, request)


@router.post("/api/library/convert", dependencies=[Depends(require_session)])
async def convert_folder(request: Request, body: dict):
    """Convert (and level the volume of) every video already in a channel."""
    if CONVERT_BACKEND != "ffmpeg":
        raise HTTPException(status_code=409, detail="La conversión no está disponible en este equipo.")
    count = 0
    folders = [library.folder(FS42_DIR, tag) for tag in library_tags()]
    folders += [Path(f["path"]) for channel in all_channels() for f in channel["folders"]]
    for folder in folders:
        if True:
            for _, path, _ in _video_files(folder):
                if path.name not in SAMPLE_NAMES:
                    request.app.state.converter.add(path)
                    count += 1
    return {"ok": True, "queued": count}


class USBDevice(BaseModel):
    device: str


class USBImportBody(BaseModel):
    device: str
    files: list[str]
    # no channel: a library category or program
    channel: str | None = None
    tag: str | None = None


def _usb_available():
    if USB_BACKEND != "udisks":
        raise HTTPException(status_code=409, detail="Este equipo no puede leer pendrives.")


def _usb_call(fn, *args):
    try:
        return fn(*args)
    except usb.USBError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/api/usb", dependencies=[Depends(require_session)])
async def usb_drives(request: Request):
    if USB_BACKEND != "udisks":
        return {"drives": [], "job": request.app.state.usb_job.status()}
    drives = await asyncio.to_thread(_usb_call, usb.list_drives)
    return {"drives": drives, "job": request.app.state.usb_job.status()}


@router.post("/api/usb/open", dependencies=[Depends(require_session)])
async def usb_open(body: USBDevice):
    _usb_available()
    root = await asyncio.to_thread(_usb_call, usb.mount, body.device)
    files = await asyncio.to_thread(usb.list_videos, root, VIDEO_EXTENSIONS)
    return {"mountpoint": root, "files": files}


@router.post("/api/usb/import", dependencies=[Depends(require_session)])
async def usb_import(body: USBImportBody, request: Request):
    _usb_available()
    ch, folder = find_folder(body.channel or None, body.tag)
    root = await asyncio.to_thread(_usb_call, usb.mount, body.device)
    if not body.files:
        raise HTTPException(status_code=400, detail="Elige al menos un video.")
    items = []
    for rel in body.files:
        src = _usb_call(usb.resolve, root, rel)
        if src.suffix.lower() not in VIDEO_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"{src.name} no parece un video.")
        items.append((src, folder, lambda f, n: unique_path(f, safe_filename(n))))
    total = sum(src.stat().st_size for src, _, _ in items)
    if usb.free_space(folder.parent if not folder.exists() else folder) - total < DISK_RESERVE_BYTES:
        raise HTTPException(status_code=507, detail="No hay espacio suficiente en el disco de la tele.")
    app_ = request.app
    client = fs42_client(request)

    def on_file(dest_folder, target):
        after_new_video(dest_folder)
        queue_conversion(app_, target)

    _usb_call(app_.state.usb_job.start, items, on_file, lambda: from_thread(rebuild_for, client, ch, body.tag))
    return {"ok": True, "job": app_.state.usb_job.status()}


@router.get("/api/usb/import", dependencies=[Depends(require_session)])
async def usb_import_status(request: Request):
    return request.app.state.usb_job.status()


@router.post("/api/usb/eject", dependencies=[Depends(require_session)])
async def usb_eject(body: USBDevice, request: Request):
    _usb_available()
    if request.app.state.usb_job.status()["running"]:
        raise HTTPException(status_code=409, detail="Espera a que termine de copiar.")
    await asyncio.to_thread(_usb_call, usb.unmount, body.device)
    return {"ok": True}

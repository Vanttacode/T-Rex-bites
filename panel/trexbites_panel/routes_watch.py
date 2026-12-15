"""Watch a channel on another screen."""

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()


@router.get("/ver", include_in_schema=False)
async def watch_page():
    return FileResponse(STATIC_DIR / "ver.html", headers={"Cache-Control": "no-cache"})


@router.get("/api/watch/{name}", dependencies=[Depends(require_session)])
async def watch_now(name: str):
    conf = _station_or_404(name)
    playing = await asyncio.to_thread(watch.now_playing, FS42_DIR, conf["network_name"])
    if not playing or playing.get("is_stream"):
        return {"playing": None, "long_name": conf.get("network_long_name") or name}
    path = watch.resolve_media(FS42_DIR, playing["path"], media_roots())
    if path is None:
        return {"playing": None, "long_name": conf.get("network_long_name") or name}
    playing["url"] = f"/api/watch/{name}/media?p={quote(str(path))}"
    playing.pop("path", None)
    return {"playing": playing, "long_name": conf.get("network_long_name") or name}


@router.get("/api/watch/{name}/media", dependencies=[Depends(require_session)])
async def watch_media(name: str, p: str):
    _station_or_404(name)
    path = watch.resolve_media(FS42_DIR, p, media_roots())
    if path is None:
        raise HTTPException(status_code=404, detail="Ese video ya no está.")
    return FileResponse(path, headers={"Cache-Control": "no-store"})

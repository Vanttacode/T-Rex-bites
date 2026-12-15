"""Comerciales: the break shared by every channel and its music."""

from fastapi import APIRouter

from .core import *  # noqa: F401,F403

router = APIRouter()

MAX_MUSIC_BYTES = 40 * 1024 * 1024


class ReadyBody(BaseModel):
    enabled: bool


@router.get("/api/tanda", dependencies=[Depends(require_session)])
async def get_tanda(request: Request):
    return tanda_summary(request.app)


@router.put("/api/tanda/ready", dependencies=[Depends(require_session)])
async def set_ready(body: ReadyBody, request: Request):
    t = request.app.state.tanda
    folder = t.folder
    t.set_ready(body.enabled)
    if body.enabled and has_videos(t.ready_on):
        remove_placeholder(folder)
    fill_if_empty(folder, channels.TANDA_TAG)  # with none of its own, the break shows the T-Rex ident
    rebuild_for(fs42_client(request), None, channels.TANDA_TAG)
    return tanda_summary(request.app)


@router.post("/api/tanda/music", dependencies=[Depends(require_session)])
async def upload_music(request: Request, file: UploadFile = File(...)):
    data = await file.read(MAX_MUSIC_BYTES + 1)
    if len(data) > MAX_MUSIC_BYTES:
        raise HTTPException(status_code=400, detail="La canción es muy grande (máximo 40 MB).")
    if not data:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    t = request.app.state.tanda
    try:
        t.set_music(data, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    t.sync_later(force=True)
    return {**tanda_summary(request.app), "message": "Música guardada. Los comerciales y cortinillas se rehacen en unos minutos."}


@router.delete("/api/tanda/music", dependencies=[Depends(require_session)])
async def reset_music(request: Request):
    t = request.app.state.tanda
    t.reset_music()
    t.sync_later(force=True)
    return {**tanda_summary(request.app), "message": "Vuelve la música de T-Rex Bites."}

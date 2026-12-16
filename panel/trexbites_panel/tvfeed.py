"""T-REX BITES TV: the channel T-Rex Bites programs for every TV.

Every week T-Rex Bites publishes the channel's programming: a JSON file (the
"feed") with the week's schedule and the videos it plays. Each TV checks it at
night, downloads only the videos it doesn't have yet, puts the new schedule on
the channel and removes the videos that are no longer in it. Parents watch the
channel but don't edit it; their own channels are never touched.

The feed:

    {
      "version": "2026-W51",
      "videos": [
        {"tag": "dibujos", "file": "ep01.mp4", "url": "https://...",
         "sha256": "<64 hex>", "size": 123456}
      ],
      "week": {
        "monday": [
          {"start": 7, "end": 12, "tags": ["dibujos"], "mode": "random"},
          {"start": 20, "kind": "signoff"}
        ]
      }
    }

Tags are folders inside the channel's own content folder
(catalog/biblioteca/_trexbitestv/<tag>), so they never mix with the family's
library. Until the first feed arrives the channel plays the starter videos the
installer puts in _trexbitestv/inicio (T-Rex Bites' own commercials).
"""

import asyncio
import datetime as dt
import hashlib
import json
import logging
import os
import re
import shutil
import time
from pathlib import Path

import httpx

from . import channels, library

log = logging.getLogger("trexbites.tvfeed")

STARTER_TAG = channels.STARTER_TAG
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov", ".avi")
MAX_VIDEOS = 2000
# room left free on the disk for the family's own videos and recordings
KEEP_FREE = 2 * 1024 ** 3
SYNC_HOUR = 2
TIMEOUT = httpx.Timeout(30, read=120)


class FeedError(ValueError):
    """A feed that can't be used; the message is shown in the panel."""


# ---------- where things are ----------

def content_root(fs42_dir):
    return library.root(fs42_dir) / channels.MANAGED_TAG_ROOT


def feed_url(trex_conf, default_repo):
    """TREX_TV_FEED in trexbites.conf, or the weekly release of the repository."""
    repo = default_repo
    try:
        for line in Path(trex_conf).read_text().splitlines():
            m = re.match(r'\s*TREX_TV_FEED="(https://[^"\s]+)"', line)
            if m:
                return m.group(1)
            m = re.match(r'\s*TREX_REPO="([\w.-]+/[\w.-]+)"', line)
            if m:
                repo = m.group(1)
    except OSError:
        pass
    return f"https://github.com/{repo}/releases/download/trexbites-tv/programacion.json"


def channel_limit(trex_conf, default=channels.USER_CHANNELS):
    """How many channels parents can make: TREX_CANALES in trexbites.conf (Pro levels)."""
    try:
        for line in Path(trex_conf).read_text().splitlines():
            m = re.match(r'\s*TREX_CANALES="?(\d{1,2})"?\s*$', line)
            if m:
                return max(default, int(m.group(1)))
    except OSError:
        pass
    return default


# ---------- reading the feed ----------

def _slug(value, what):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", value):
        raise FeedError(f"{what} inválido en la programación: {value!r}")
    return value


def parse(data):
    """The feed, checked: {"version", "videos": [...], "week": {day: [block]}}."""
    if not isinstance(data, dict):
        raise FeedError("La programación no tiene el formato esperado.")
    version = data.get("version")
    if not isinstance(version, str) or not 0 < len(version) <= 40:
        raise FeedError("La programación no dice qué semana es.")
    videos, seen = [], set()
    items = data.get("videos") or []
    if not isinstance(items, list) or len(items) > MAX_VIDEOS:
        raise FeedError("La lista de videos de la programación no es válida.")
    for item in items:
        if not isinstance(item, dict):
            raise FeedError("Un video de la programación no es válido.")
        tag = _slug(item.get("tag"), "Categoría")
        name = item.get("file")
        if (not isinstance(name, str) or "/" in name or "\\" in name or name.startswith(".")
                or Path(name).suffix.lower() not in VIDEO_EXTENSIONS or len(name) > 120):
            raise FeedError(f"Nombre de video inválido en la programación: {name!r}")
        url = item.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise FeedError(f"El video {name} no tiene una dirección https.")
        sha = item.get("sha256")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise FeedError(f"El video {name} no trae su huella sha256.")
        size = item.get("size")
        if not isinstance(size, int) or size <= 0:
            raise FeedError(f"El video {name} no dice cuánto pesa.")
        if (tag, name) in seen:
            continue
        seen.add((tag, name))
        videos.append({"tag": tag, "file": name, "url": url, "sha256": sha, "size": size})
    tags = {v["tag"] for v in videos}
    week = data.get("week")
    if not isinstance(week, dict):
        raise FeedError("La programación no trae la grilla de la semana.")
    clean = {}
    for day in channels.DAYS:
        blocks = week.get(day) or []
        if not isinstance(blocks, list):
            raise FeedError("La grilla de la semana no es válida.")
        out = []
        for block in blocks:
            if not isinstance(block, dict):
                raise FeedError("Un bloque de la grilla no es válido.")
            if block.get("kind") == channels.SIGNOFF:
                out.append({"start": block.get("start"), "end": (block.get("start") or 0) + 1,
                            "kind": channels.SIGNOFF})
                continue
            btags = block.get("tags")
            if not isinstance(btags, list) or not btags or any(t not in tags for t in btags):
                raise FeedError("Un bloque de la grilla usa una categoría sin videos.")
            out.append({**{k: block[k] for k in ("start", "end", "mode", "breaks", "min_minutes", "max_minutes")
                           if k in block},
                        "kind": "show", "tags": [managed_tag(t) for t in btags]})
        clean[day] = out
    return {"version": version, "videos": videos, "week": clean}


managed_tag = channels.managed_tag


def missing(feed, root):
    """Videos of the feed that aren't on disk yet (or are incomplete)."""
    todo = []
    for v in feed["videos"]:
        path = Path(root) / v["tag"] / v["file"]
        try:
            if path.stat().st_size == v["size"]:
                continue
        except OSError:
            pass
        todo.append(v)
    return todo


def leftovers(feed, root):
    """Files in the channel's folders that the feed no longer uses (starter videos stay)."""
    keep = {(v["tag"], v["file"]) for v in feed["videos"]}
    extra = []
    root = Path(root)
    if not root.is_dir():
        return extra
    for folder in root.iterdir():
        if not folder.is_dir() or folder.name == STARTER_TAG or folder.name.startswith("."):
            continue
        for path in folder.iterdir():
            if path.is_file() and (folder.name, path.name) not in keep:
                extra.append(path)
    return extra


def free_space(path):
    path = Path(path)
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


# ---------- syncing ----------

class TVFeed:
    """Checks the feed at night (or when asked) and updates T-REX BITES TV."""

    def __init__(self, fs42_dir, state_path, url, fetch=None, download=None):
        self.fs42_dir = Path(fs42_dir)
        self.state_path = Path(state_path)
        self.url = url
        self._fetch = fetch or self._fetch_json
        self._download = download or self._download_file
        self.running = False
        self.progress = None
        self.last_day = None

    # state shown in the panel: {"version", "synced", "checked", "status", "message"}
    def state(self):
        try:
            return json.loads(self.state_path.read_text())
        except (OSError, ValueError):
            return {}

    def _save_state(self, **changes):
        data = {**self.state(), **changes}
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        os.replace(tmp, self.state_path)

    def status(self):
        return {**self.state(), "running": self.running, "progress": self.progress}

    @staticmethod
    async def _fetch_json(url):
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            resp = await client.get(url, headers={"Cache-Control": "no-cache"})
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def _download_file(url, dest, sha256):
        digest = hashlib.sha256()
        tmp = dest.with_name(f".{dest.name}.parte")
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                with open(tmp, "wb") as out:
                    async for chunk in resp.aiter_bytes(1024 * 1024):
                        digest.update(chunk)
                        await asyncio.to_thread(out.write, chunk)
        if digest.hexdigest() != sha256:
            tmp.unlink(missing_ok=True)
            raise FeedError(f"El video {dest.name} llegó dañado.")
        os.replace(tmp, dest)

    def due(self, now):
        """Once a night, at SYNC_HOUR."""
        return now.hour == SYNC_HOUR and self.last_day != now.date()

    async def sync(self, save_channel, now=None):
        """Bring T-REX BITES TV up to the published week.

        save_channel(conf, is_new) stores the channel on the TV. Returns a short
        message for the panel."""
        if self.running:
            return "Ya se está actualizando."
        self.running = True
        self.last_day = (now or dt.datetime.now()).date()
        try:
            return await self._sync(save_channel)
        except (httpx.HTTPError, ValueError) as e:
            msg = str(e) if isinstance(e, FeedError) else "No se pudo descargar la programación. ¿La tele tiene internet?"
            self._save_state(status="error", message=msg, checked=int(time.time()))
            log.warning("T-REX BITES TV: %s", e)
            return msg
        finally:
            self.running = False
            self.progress = None

    async def _sync(self, save_channel):
        data = await self._fetch(self.url)
        if data is None:
            msg = "Todavía no hay programación nueva publicada."
            self._save_state(status="ok", message=msg, checked=int(time.time()))
            return msg
        feed = parse(data)
        root = content_root(self.fs42_dir)
        todo = missing(feed, root)
        need = sum(v["size"] for v in todo)
        if need and free_space(root) - need < KEEP_FREE:
            raise FeedError("No hay espacio en el disco para la programación nueva de T-REX BITES TV.")
        for n, v in enumerate(todo, 1):
            self.progress = f"Descargando {n} de {len(todo)}"
            folder = root / v["tag"]
            folder.mkdir(parents=True, exist_ok=True)
            await self._download(v["url"], folder / v["file"], v["sha256"])
        valid = {managed_tag(v["tag"]) for v in feed["videos"]}
        changed = (self.state().get("version") != feed["version"]) or bool(todo)
        if changed:
            await save_channel(feed["week"], valid)
        for path in leftovers(feed, root):
            path.unlink(missing_ok=True)
        msg = (f"T-REX BITES TV actualizado: semana {feed['version']}." if changed
               else f"T-REX BITES TV ya está al día (semana {feed['version']}).")
        self._save_state(status="ok", message=msg, version=feed["version"],
                         checked=int(time.time()), **({"synced": int(time.time())} if changed else {}))
        return msg

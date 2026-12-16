"""Shared settings and helpers of the T-Rex Bites panel (used by app.py and the routes_* modules)."""

import asyncio
import datetime as dt
import json
import logging
import os
import re
import shutil
import subprocess
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from urllib.parse import quote
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import activacion, backup, bedtime, channels, library, media, migrate, tvfeed, updates, usb, watch
from .fs42 import FS42Client, FS42Error
from .history import History
from .state import PanelState, _hash_pin
import hashlib
import hmac
import secrets
from .wifi import HOTSPOT_IP, WifiManager, validate as validate_wifi

# the FastAPI app, set by app.py (helpers that run outside a request use it)
APP = None

log = logging.getLogger("trexbites.panel")

FS42_DIR = Path(os.environ.get("TREXBITES_FS42_DIR", "/opt/trexbites/fieldstation42"))

FS42_URL = os.environ.get("TREXBITES_FS42_URL", "http://127.0.0.1:4242")

STATE_PATH = Path(os.environ.get("TREXBITES_STATE", "/var/lib/trexbites/panel.json"))

HISTORY_PATH = Path(os.environ.get("TREXBITES_HISTORY", "/var/lib/trexbites/history.db"))

PLACEHOLDER = Path(os.environ.get("TREXBITES_PLACEHOLDER", "/opt/trexbites/media/_bienvenida_trexbites.mp4"))

IDENT = Path(os.environ.get("TREXBITES_IDENT", "/opt/trexbites/media/_ident_trexbites.mp4"))

VERSION_FILE = Path(os.environ.get("TREXBITES_VERSION_FILE", "/opt/trexbites/VERSION"))

UPDATE_STATE = Path(os.environ.get("TREXBITES_UPDATE_STATE", "/var/lib/trexbites/update.json"))

TREX_CONF = Path(os.environ.get("TREXBITES_CONF", "/opt/trexbites/trexbites.conf"))

# "systemd" starts trexbites-update.service; "none" disables it (development, tests)
UPDATE_BACKEND = os.environ.get("TREXBITES_UPDATE", "systemd")

MAX_LOGO_BYTES = 5 * 1024 * 1024

# "systemd" switches the screen for bedtime; "none" only computes it (development, tests)
POWER_BACKEND = os.environ.get("TREXBITES_POWER", "systemd")

# "nmcli" manages WiFi through NetworkManager; "none" disables it (development, tests)
WIFI_BACKEND = os.environ.get("TREXBITES_WIFI", "nmcli")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

STATE_DIR = STATE_PATH.parent

# second name the TV announces on the network: the phone remote
REMOTE_HOST = os.environ.get("TREXBITES_REMOTE_HOST", "control.local")

MEDIA_CACHE = Path(os.environ.get("TREXBITES_MEDIA_CACHE", str(STATE_DIR / "media.json")))

THUMBS_DIR = Path(os.environ.get("TREXBITES_THUMBS", str(STATE_DIR / "thumbs")))

# fs42.service reads TREX_TRANSITION (channel change effect) from here
PLAYER_ENV = Path(os.environ.get("TREXBITES_PLAYER_ENV", str(STATE_DIR / "player.env")))

LOGO_IMAGE = Path(os.environ.get("TREXBITES_LOGO_IMAGE", "/opt/trexbites/media/logo_trexbites.png"))

OSD_CONF = Path(os.environ.get("TREXBITES_OSD", str(FS42_DIR / "osd" / "osd.json")))

MEDIA_DIR = Path(os.environ.get("TREXBITES_MEDIA_DIR", "/srv/trexbites"))

# "udisks" mounts USB sticks; "none" disables it (development, tests)
USB_BACKEND = os.environ.get("TREXBITES_USB", "udisks")

# "ffmpeg" converts heavy videos in the background; "none" disables it (tests)
CONVERT_BACKEND = os.environ.get("TREXBITES_CONVERT", "ffmpeg")

GUIDE_MUSIC_DIR = "_guia_musica"

AUDIO_EXTENSIONS = {".mp3"}

TRANSITIONS = {
    "long": "Estática (como tele antigua)",
    "short": "Corto (un poco de interferencia)",
    "none": "Ninguno (cambio directo)",
}

DEFAULT_TV = {
    "transition": "long",
    # convert heavy videos / level their volume; "night": only from 1 to 6 or while the TV sleeps
    "convert": True,
    "normalize": True,
    "convert_when": "night",
    # where the picture goes: "auto" (the TV when one is plugged in), "tv", "mirror", "laptop"
    "display": "auto",
    # sound, in percent: when the TV starts, and the most the remote can reach
    "volume_start": 50,
    "volume_max": 100,
    # minutes of TV per day (0 = no limit)
    "daily_limit": 0,
    # the phone remote: "pin" (parents' PIN), "kids" (its own PIN) or "open" (no PIN)
    "remote_access": "pin",
    "kids_pin": "",
    "auto_backup": True,
    "auto_update": False,
}
DISPLAY_MODES = {
    "auto": "Automático: la tele si está conectada por HDMI",
    "tv": "Solo la tele (HDMI)",
    "mirror": "Las dos pantallas (espejo)",
    "laptop": "Solo la pantalla del computador",
}
REMOTE_ACCESS = {
    "pin": "Con el PIN de padres",
    "kids": "Con un PIN para niños (solo control, sin panel)",
    "open": "Sin PIN (cualquiera en el WiFi de la casa)",
}
# read by the TV helper (screens, sound) running in the tv user's session
TV_ENV = Path(os.environ.get("TREXBITES_TV_ENV", str(STATE_DIR / "tv.env")))
# shown by trexbites-bedtime.service: "¡A dormir!" or "Se acabó la tele por hoy"
SLEEP_SCREEN = Path(os.environ.get("TREXBITES_SLEEP_SCREEN", str(STATE_DIR / "pantalla.png")))
MEDIA_ASSETS = Path(os.environ.get("TREXBITES_MEDIA_ASSETS", "/opt/trexbites/media"))
# refreshes channels without cutting the air (system/trexbites-refresh.py)
REFRESH_SCRIPT = Path(os.environ.get("TREXBITES_REFRESH", "/opt/trexbites/bin/trexbites-refresh.py"))
AUTO_BACKUP_DIR = Path(os.environ.get("TREXBITES_BACKUPS", str(MEDIA_DIR / "respaldos")))
AUTO_BACKUP_KEEP = 6
# what happened lately, in Spanish, for Ajustes → Estado de la tele
EVENTS = deque(maxlen=150)


def log_event(level, message):
    """level: "ok" | "info" | "warn" | "error"."""
    EVENTS.appendleft({"time": dt.datetime.now().isoformat(timespec="seconds"), "level": level, "message": message})
    (log.warning if level in ("warn", "error") else log.info)("%s", message)


def write_tv_env(settings):
    """Settings the TV helper reads every few seconds (screens and sound)."""
    TV_ENV.parent.mkdir(parents=True, exist_ok=True)
    tmp = TV_ENV.with_suffix(".tmp")
    tmp.write_text(
        f"TREX_DISPLAY={settings['display']}\n"
        f"TREX_VOLUME_START={int(settings['volume_start'])}\n"
        f"TREX_VOLUME_MAX={int(settings['volume_max'])}\n"
    )
    os.replace(tmp, TV_ENV)


def convert_allowed():
    """Heavy conversions wait for the night or for the TV to be asleep."""
    if APP is None:
        return True
    settings = tv_settings(APP.state.panel)
    if settings.get("convert_when") != "night":
        return True
    power = getattr(APP.state, "power", {}) or {}
    return power.get("state") != "on" or 1 <= dt.datetime.now().hour < 6

PLACEHOLDER_NAME = "_bienvenida_trexbites.mp4"

LOOP_SECONDS = 20

SESSION_COOKIE = "trexbites_session"

SESSION_MAX_AGE = 365 * 24 * 60 * 60

LOGIN_MAX_FAILURES = 5

LOGIN_WINDOW_SECONDS = 5 * 60

# keep this much disk free so the system never fills up completely
DISK_RESERVE_BYTES = 1024**3

VIDEO_EXTENSIONS = {".mp4", ".m4v", ".mkv", ".avi", ".mov", ".webm", ".mpg", ".mpeg", ".ts", ".wmv", ".flv"}


def bedtime_settings(state):
    return {**bedtime.DEFAULT_SETTINGS, **(state.get("bedtime") or {})}


def tv_settings(state):
    return {**DEFAULT_TV, **(state.get("tv") or {})}


def from_thread(fn, *args):
    """Run fn on the event loop (rebuilds are scheduled there) from a worker thread."""
    loop = getattr(APP.state, "loop", None)
    if loop and loop.is_running():
        loop.call_soon_threadsafe(fn, *args)


def tag_of_path(path):
    """Library tag ("dibujos/bluey") of a video file, or None (a channel's own folder)."""
    try:
        rel = Path(path).resolve().relative_to(library.root(FS42_DIR).resolve())
    except (ValueError, OSError):
        return None
    parts = [p for p in rel.parts[:-1] if not _is_hint(p)]
    if not parts or parts[0] == library.CHANNELS_DIR:
        return None
    return "/".join(parts[:2])


def _converted(path):
    """A video was converted (maybe renamed to .mp4): the channels that use it rescan."""
    tag = tag_of_path(path)

    def schedule():
        client = APP.state.fs42
        names = channels.channels_using(FS42_DIR / "confs", tag) if tag else []
        if not tag:
            names = [c["network_name"] for c in channels.load_stations(FS42_DIR / "confs") if channels.is_channel(c)]
        for name in names:
            client.schedule_rebuild(name)

    from_thread(schedule)


def next_up_videos(tag):
    """The library videos of a tag, for its "A continuación" clip."""
    folder = library.folder(FS42_DIR, tag)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*")
                  if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS and p.name not in SAMPLE_NAMES
                  and not p.name.startswith("."))


def next_up_label(tag):
    """The program's own name: "Dibujos animados › Bluey" shows "Bluey"."""
    return library.label_of(library.load(FS42_DIR), tag).split("›")[-1].strip()


def next_up_new(tag):
    """A tag got its first "A continuación" clip: its channels add it to the schedule."""
    def schedule():
        for name in channels.channels_using(FS42_DIR / "confs", tag):
            APP.state.fs42.schedule_rebuild(name)

    from_thread(schedule)


def next_up_refresh(app_, names=None):
    """Make or refresh the "A continuación" clips (cheap when nothing changed)."""
    stations = channels.load_stations(FS42_DIR / "confs")
    if names is not None:
        stations = [c for c in stations if c.get("network_name") in names]
    # the generic clip first, so the schedule never waits for ffmpeg
    channels.fill_next_up(stations, FS42_DIR, break_bumper("_a_continuacion_trexbites.mp4"))
    app_.state.next_up.request(channels.next_up_tags(stations))


def rebuild_all(client, restart=False):
    for conf in channels.load_stations(FS42_DIR / "confs"):
        if channels.is_channel(conf):
            client.schedule_rebuild(conf["network_name"], restart=restart)


_login_failures = defaultdict(deque)


def panel_state(request: Request) -> PanelState:
    return request.app.state.panel


def fs42_client(request: Request) -> FS42Client:
    return request.app.state.fs42


def require_session(request: Request):
    if not panel_state(request).valid_session(request.cookies.get(SESSION_COOKIE)):
        raise HTTPException(status_code=401, detail="Ingresa el PIN.")


REMOTE_COOKIE = "trexbites_remote"


def remote_token(state):
    """Cookie value of a kids' remote session: changes with the parents' PIN and the kids' PIN."""
    kids = tv_settings(state).get("kids_pin") or ""
    return hmac.new(state.session_token().encode(), f"remote-{kids}".encode(), "sha256").hexdigest()


def remote_role(request: Request):
    """"parent", "kids" or "open" when this browser may use the remote, else None."""
    state = panel_state(request)
    if state.valid_session(request.cookies.get(SESSION_COOKIE)):
        return "parent"
    mode = tv_settings(state).get("remote_access")
    if mode == "open":
        return "open"
    cookie = request.cookies.get(REMOTE_COOKIE)
    if mode == "kids" and cookie and hmac.compare_digest(cookie, remote_token(state)):
        return "kids"
    return None


def require_remote(request: Request):
    """The phone remote: parents, and kids when Ajustes allows it."""
    if remote_role(request) is None:
        raise HTTPException(status_code=401, detail="Ingresa el PIN.")


def set_session_cookie(response, state: PanelState):
    response.set_cookie(
        SESSION_COOKIE, state.session_token(), max_age=SESSION_MAX_AGE, httponly=True, samesite="strict", path="/"
    )


def _client_ip(request: Request):
    return request.client.host if request.client else "?"


def _login_blocked(ip):
    failures = _login_failures[ip]
    now = time.monotonic()
    while failures and now - failures[0] > LOGIN_WINDOW_SECONDS:
        failures.popleft()
    return len(failures) >= LOGIN_MAX_FAILURES


def all_channels():
    return channels.channel_summaries(FS42_DIR / "confs", FS42_DIR)


def library_tree():
    return library.load(FS42_DIR)


def library_tags():
    return [tag for tag, _ in library.content_tags(library_tree())]


def find_folder(channel_name, tag):
    """(channel summary or None, folder). Without a channel, tag is a library
    category or program; with one, it is one of that channel's own folders."""
    tag = tag or None
    if not channel_name:
        if tag == channels.TANDA_TAG:
            return None, channels.tanda_folder(FS42_DIR)
        if tag and tag in library_tags():
            return None, library.folder(FS42_DIR, tag)
        raise HTTPException(status_code=404, detail="Esa categoría o programa no existe.")
    for channel in all_channels():
        if channel["name"] != channel_name:
            continue
        for folder in channel["folders"]:
            if folder["tag"] == tag:
                return channel, Path(folder["path"])
    raise HTTPException(status_code=404, detail="Ese canal o carpeta no existe.")


def rebuild_for(client, channel, tag):
    """Rescan what a change in this folder affects."""
    if channel:
        client.schedule_rebuild(channel["name"])
    elif tag == channels.TANDA_TAG:
        for name in channels.channels_with_ads(FS42_DIR / "confs"):
            client.schedule_rebuild(name)
    else:
        for name in channels.channels_using(FS42_DIR / "confs", tag):
            client.schedule_rebuild(name)


_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_filename(name):
    name = _UNSAFE_CHARS.sub("_", Path(name or "").name).strip().strip(".")
    if not name:
        raise HTTPException(status_code=400, detail="El archivo no tiene nombre.")
    if Path(name).suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Ese archivo no parece un video.")
    if len(name.encode()) > 200:
        stem, suffix = Path(name).stem, Path(name).suffix
        name = stem.encode()[: 200 - len(suffix.encode())].decode(errors="ignore") + suffix
    return name


def unique_path(folder, name):
    target = folder / name
    stem, suffix = target.stem, target.suffix
    n = 2
    while target.exists():
        target = folder / f"{stem} ({n}){suffix}"
        n += 1
    return target


def _when_of(parts):
    """Spanish description of hint folders, e.g. ("prime", "saturday") -> "Noche · Sábado"."""
    names = {**channels.WHEN_PARTS, **channels.WHEN_DAYS, **channels.WHEN_MONTHS}
    return " · ".join(names.get(p, p).split(" (")[0] for p in parts)


def _is_hint(name):
    return name in channels.WHEN_PARTS or name in channels.WHEN_DAYS or name in channels.WHEN_MONTHS


def _video_files(folder, extensions=None):
    """(relative name, Path) for the videos in a folder and in its "when" hint
    subfolders (program subfolders are listed on their own)."""
    extensions = extensions or VIDEO_EXTENSIONS
    if not folder.is_dir():
        return []
    found = []

    def walk(directory, parts):
        for path in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
            if path.is_dir() and _is_hint(path.name) and len(parts) < 3:
                walk(path, parts + (path.name,))
            elif path.is_file() and path.suffix.lower() in extensions:
                found.append(("/".join(parts + (path.name,)), path, parts))

    walk(folder, ())
    return found


def list_videos(folder, info=None, extensions=None):
    videos = []
    for rel, path, parts in _video_files(folder, extensions):
        st = path.stat()
        probe = info.cached(path) if info else None
        videos.append(
            {
                "name": rel,
                "file": path.name,
                "size": st.st_size,
                "modified": int(st.st_mtime),
                "when": _when_of(parts) if parts else None,
                "duration": probe.get("duration") if probe else None,
                # the sample clips T-Rex Bites puts in empty folders
                "placeholder": path.name in SAMPLE_NAMES,
            }
        )
    return videos


def has_videos(folder):
    """True if the folder, or any folder inside it, holds a video."""
    if not folder.is_dir():
        return False
    return any(p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS for p in folder.rglob("*"))


SAMPLE_FOR = {channels.TANDA_TAG: "ident", channels.COMMERCIAL_TAG: "ident", channels.BUMPS_TAG: "ident", channels.FIXED_TAG: None}


def fill_if_empty(folder, tag=None):
    """FieldStation42 needs at least one video per category: empty folders get
    a sample clip (the short "Ya volvemos" ident for commercials and cortinillas)."""
    folder.mkdir(parents=True, exist_ok=True)
    kind = SAMPLE_FOR.get(tag, "ident" if (tag or "").startswith(channels.PAUTA_PREFIX) else "placeholder")
    if tag is None and folder.name == channels.COMMERCIAL_DIR:
        kind = "ident"
    if tag == channels.BUMPS_TAG:
        # "Ya volvemos" opens each break and "A continuación" closes it
        for where, name in BREAK_BUMPERS.items():
            sub, src = folder / where, break_bumper(name)
            if src.is_file() and not (sub.is_dir() and any(sub.iterdir())):
                sub.mkdir(exist_ok=True)
                shutil.copyfile(src, sub / name)
    # the cortinillas' own subfolders do not count: the gaps need one in the folder itself
    filled = (any(p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS for p in folder.iterdir())
              if tag == channels.BUMPS_TAG else has_videos(folder))
    if kind is None or filled:
        return
    if kind == "ident" and IDENT.is_file():
        shutil.copyfile(IDENT, folder / IDENT_NAME)
    elif kind == "placeholder" and PLACEHOLDER.is_file():
        shutil.copyfile(PLACEHOLDER, folder / PLACEHOLDER_NAME)


def remove_placeholder(folder):
    for name in SAMPLE_NAMES:
        (folder / name).unlink(missing_ok=True)


IDENT_NAME = "_ident_trexbites.mp4"

BREAK_BUMPERS = {"pre": "_ya_volvemos_trexbites.mp4", "post": "_a_continuacion_trexbites.mp4"}

SAMPLE_NAMES = {PLACEHOLDER_NAME, IDENT_NAME, *BREAK_BUMPERS.values()}


def break_bumper(name):
    """A break cortinilla: the one made with the tanda's music, else the installer's."""
    made = STATE_DIR / name
    return made if made.is_file() else MEDIA_ASSETS / name


def bump_folders():
    """Every channel's cortinillas folder (they get the break cortinillas)."""
    found = []
    for conf in channels.load_stations(FS42_DIR / "confs"):
        folder = channels.bump_folder(conf, FS42_DIR)
        if folder:
            found.append(folder)
    return found


def tanda_changed():
    """New commercials or cortinillas were made: the channels with breaks pick them up."""
    def schedule():
        for conf in channels.load_stations(FS42_DIR / "confs"):
            if channels.is_channel(conf):
                APP.state.fs42.schedule_rebuild(conf["network_name"])

    from_thread(schedule)


def tanda_summary(app_):
    t = app_.state.tanda
    folder = t.folder
    own = list_videos(folder, app_.state.media) if folder.is_dir() else []
    return {
        "folder": {"tag": channels.TANDA_TAG, "label": channels.folder_label(channels.TANDA_TAG), "videos": own},
        "ready": {"enabled": t.ready_enabled(), "items": t.ready_list()},
        "music": {**t.music_info(), "error": t.error},
        "channels": [c["long_name"] for c in all_channels() if (c.get("ads") or {}).get("enabled")],
    }


def ensure_folders(conf):
    """A channel's own folders, with the sample clips FieldStation42 needs."""
    for tag, folder in channels.station_folders(conf, FS42_DIR):
        fill_if_empty(folder, tag)
    if channels.ads_enabled(conf):
        fill_if_empty(channels.tanda_folder(FS42_DIR), channels.TANDA_TAG)
    bumps = channels.bump_folder(conf, FS42_DIR)
    if bumps:
        fill_if_empty(bumps, channels.BUMPS_TAG)
    channels.logo_folder(conf, FS42_DIR).mkdir(parents=True, exist_ok=True)


def ensure_library():
    for tag in library_tags():
        fill_if_empty(library.folder(FS42_DIR, tag), tag)


def media_roots():
    """Folders whose videos may be sent to a browser (watching on another screen)."""
    return [FS42_DIR / "catalog", FS42_DIR / "runtime", MEDIA_DIR, LOGO_IMAGE.parent, PLACEHOLDER.parent]


def media_root():
    root = FS42_DIR / "catalog"
    return root if root.exists() else FS42_DIR


def is_remote_host(request: Request):
    host = (request.headers.get("host") or "").split(":")[0].lower()
    return host == REMOTE_HOST or host.startswith(REMOTE_HOST.split(".")[0] + ".")


def when_subfolder(part="", day="", month=""):
    """Hint folders for "when may this play": morning/saturday/December."""
    parts = []
    for value, allowed in ((part, channels.WHEN_PARTS), (day, channels.WHEN_DAYS), (month, channels.WHEN_MONTHS)):
        if value:
            if value not in allowed:
                raise HTTPException(status_code=400, detail="Momento inválido.")
            parts.append(value)
    return Path(*parts) if parts else Path()


def after_new_video(folder):
    """A real video arrived in folder: the sample clips there (and in the
    category above a program) are no longer needed."""
    remove_placeholder(folder)
    parent = folder.parent
    if parent.name not in ("catalog", channels.PAUTAS_DIR) and (parent / PLACEHOLDER_NAME).exists():
        remove_placeholder(parent)


def queue_conversion(app_, path):
    settings = tv_settings(app_.state.panel)
    if CONVERT_BACKEND == "ffmpeg" and (settings["convert"] or settings["normalize"]):
        app_.state.converter.add(path)


def listed_video(folder, name, extensions=None):
    """Only a video already listed in this folder (or its "when" subfolders) can be touched."""
    for rel, path, _ in _video_files(folder, extensions):
        if rel == name:
            return path
    raise HTTPException(status_code=404, detail="Ese video no existe.")


def _confs_dir():
    return FS42_DIR / "confs"


def _channel_error(e):
    return HTTPException(status_code=400, detail=str(e))


async def _save_on_tv(coro):
    try:
        await coro
    except FS42Error as e:
        raise HTTPException(status_code=502, detail=f"No se pudo guardar: {e}")


# T-REX BITES TV: "systemd"-style backends download the weekly programming; "none" disables it (tests)
TV_FEED_BACKEND = os.environ.get("TREXBITES_TV_FEED", "http")
TV_FEED_STATE = Path(os.environ.get("TREXBITES_TV_FEED_STATE", str(STATE_DIR / "trexbites_tv.json")))


def channel_limit():
    """How many channels the parents can make: 2, or what the license says (Pro levels)."""
    if LICENSE_BACKEND == "none" or APP is None:
        return tvfeed.channel_limit(TREX_CONF)
    return APP.state.activation.status()["canales"]


# activation: the TV only plays with a license made for this box (licencia.py)
LICENSE_BACKEND = os.environ.get("TREXBITES_LICENCIA", "http")
# what the panel still answers while the box is not activated: logging in and
# the WiFi (needed to reach the server), and the activation itself
NOT_ACTIVATED_API = ("/api/session", "/api/login", "/api/logout", "/api/pin", "/api/wifi", "/api/licencia")


def license_info():
    if LICENSE_BACKEND == "none" or APP is None:
        return {"estado": "activa", "codigo": "", "serial": None, "canales": channel_limit(), "nivel": "normal"}
    return APP.state.activation.public()


def is_activated():
    return license_info()["estado"] in ("activa", "gracia")


async def save_trexbites_tv(app_, week, valid_tags):
    """Put the week's programming on T-REX BITES TV (making the channel if it's missing)."""
    client = app_.state.fs42
    stations = channels.load_stations(_confs_dir())
    current = channels.find_managed(stations)
    try:
        if current is None:
            conf = channels.managed_station_conf(stations, week, valid_tags)
            ensure_folders(conf)
            await client.create_station(conf)
            client.schedule_rebuild(conf["network_name"], restart=True, delay=2)
        else:
            conf = channels.set_managed_week(current, week, valid_tags)
            ensure_folders(conf)
            await client.update_station(current["network_name"], conf)
            client.schedule_rebuild(conf["network_name"], delay=3)
    except (channels.ChannelError, FS42Error) as e:
        raise tvfeed.FeedError(f"No se pudo poner la programación en la tele: {e}")


def editable_station(name):
    """A channel parents may change (404 if missing, 403 for T-REX BITES TV)."""
    try:
        conf = channels.find_station(_confs_dir(), name)
    except channels.ChannelError as e:
        raise HTTPException(status_code=404, detail=str(e))
    if channels.is_managed(conf):
        raise HTTPException(status_code=403, detail=channels.MANAGED_LOCKED)
    return conf


def _logo_conf(name):
    try:
        return channels.find_station(_confs_dir(), name)
    except channels.ChannelError as e:
        raise HTTPException(status_code=404, detail=str(e))


def _current_version():
    try:
        return VERSION_FILE.read_text().strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _update_state():
    try:
        return json.loads(UPDATE_STATE.read_text())
    except (OSError, ValueError):
        return {}


def _main_config_path():
    return FS42_DIR / "confs" / "main_config.json"


def _read_main_config():
    try:
        return json.loads(_main_config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_player_env(transition):
    PLAYER_ENV.parent.mkdir(parents=True, exist_ok=True)
    PLAYER_ENV.write_text(f"TREX_TRANSITION={transition}\n")


def _guide_music_folder():
    return FS42_DIR / "catalog" / GUIDE_MUSIC_DIR


def _guide_music():
    folder = _guide_music_folder()
    if not folder.is_dir():
        return []
    return [
        {"name": p.name, "size": p.stat().st_size}
        for p in sorted(folder.iterdir(), key=lambda p: p.name.lower())
        if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
    ]


def _build_guide(stations, number, messages):
    # the dinosaur on TV from the guide artwork, then the corner logo
    images = [p for p in (MEDIA_ASSETS / "guia.png", LOGO_IMAGE) if p.is_file()]
    return channels.guide_conf(stations, number, images, _guide_music_folder(), bool(_guide_music()), messages)


async def _refresh_guide(request):
    stations = channels.load_stations(_confs_dir())
    guide = channels.find_guide(stations)
    if guide:
        conf = _build_guide(stations, guide["channel_number"], guide.get("messages"))
        await _save_on_tv(fs42_client(request).update_station(guide["network_name"], conf))
        fs42_client(request).schedule_restart()


def _station_or_404(name):
    try:
        return channels.find_station(_confs_dir(), name)
    except channels.ChannelError as e:
        raise HTTPException(status_code=404, detail=str(e))


async def apply_power(app_, now=None):
    """Work out whether the TV should be on or showing "¡A dormir!", and make it so."""
    now = now or dt.datetime.now()
    state = app_.state.panel
    override = state.get("power_override")
    if override and override.get("until", 0) <= now.timestamp():
        state.set("power_override", None)
        override = None
    power_state, reason, until = bedtime.desired_state(now, bedtime_settings(state), override)
    # "Apagar en 30 minutos": when the timer ends, off until the next morning
    timer = state.get("sleep_timer")
    if timer and timer <= now.timestamp():
        state.set("sleep_timer", None)
        state.set("power_override", bedtime.make_override("off", now, bedtime_settings(state)))
        log_event("info", "Se cumplió el temporizador: la tele se apagó hasta mañana.")
        power_state, reason, until = bedtime.desired_state(now, bedtime_settings(state), state.get("power_override"))
        timer = None
    # daily limit, unless a parent gave extra time
    limit = int(tv_settings(state).get("daily_limit") or 0)
    if limit and power_state == "on" and reason != "extra":
        watched = await asyncio.to_thread(minutes_today, app_, now)
        if watched >= limit:
            power_state, reason, until = "off", "limit", bedtime.next_wake(now, bedtime_settings(state))
    if not is_activated():
        # "Esta tele no está activada" with the box's code, instead of the TV
        power_state, reason, until = "activate", "licencia", None
    if app_.state.wifi.needs_setup:
        # first start without any network: the screen explains how to set up WiFi
        power_state, reason, until = "setup", "wifi", None
    app_.state.power = {
        "state": power_state,
        "reason": reason,
        "until": until.isoformat(timespec="minutes") if until else None,
        "timer": dt.datetime.fromtimestamp(timer).isoformat(timespec="minutes") if timer else None,
    }
    if POWER_BACKEND == "systemd":
        screen = "se_acabo.png" if reason == "limit" else "a_dormir.png"
        await asyncio.to_thread(app_.state.tv_power.apply, power_state, MEDIA_ASSETS / screen, SLEEP_SCREEN)
    return app_.state.power


def minutes_today(app_, now):
    days = app_.state.history.summary(now.date(), 1)
    return days[0]["total_minutes"] if days else 0


async def announce_address(app_):
    """Once online, show on the TV where the panel is, in case trexbites.local fails."""
    wifi = app_.state.wifi
    ip = wifi.status_cache.get("ip")
    message = "Control remoto: http://control.local  ·  Panel: http://trexbites.local"
    if ip:
        message += f"  ·  o a http://{ip}"
    try:
        await app_.state.fs42.request(
            "POST", "/player/ticker", body={"message": message, "header": "T-Rex Bites conectado", "iterations": 3}
        )
        wifi.just_connected = False
    except FS42Error:
        pass  # the player may still be starting: try again on the next pass



async def begin_update(app_):
    """Start installing the newest release. Returns its tag; raises ValueError with a message."""
    checker = app_.state.updates
    await checker.refresh(updates.repo_from_conf(TREX_CONF))
    if not (checker.latest and updates.is_newer(checker.latest["tag"], _current_version())):
        raise ValueError("Ya tienes la última versión.")
    if _update_state().get("status") == "running":
        raise ValueError("Ya se está actualizando.")
    if UPDATE_BACKEND == "systemd":
        result = await asyncio.to_thread(
            subprocess.run, ["systemctl", "start", "--no-block", "trexbites-update.service"],
            capture_output=True, text=True, timeout=20)
        if result.returncode != 0:
            raise RuntimeError("No se pudo iniciar la actualización.")
    return checker.latest["tag"]


async def auto_update(app_):
    try:
        tag = await begin_update(app_)
        log_event("info", f"Actualización automática de noche a {tag}.")
    except ValueError:
        pass  # already up to date
    except Exception as e:  # GitHub unreachable, ...: try again tomorrow
        log_event("warn", f"No se pudo buscar actualizaciones de noche: {e}")


def auto_backup(app_, now):
    """A backup a week in MEDIA_DIR/respaldos (the newest AUTO_BACKUP_KEEP are kept). Returns the file or None."""
    AUTO_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(AUTO_BACKUP_DIR.glob("trexbites-respaldo-*.zip"))
    if existing and now.timestamp() - existing[-1].stat().st_mtime < 6.5 * 86400:
        return None
    data = backup.build(FS42_DIR / "confs", FS42_DIR, app_.state.panel, _current_version(), OSD_CONF)
    target = AUTO_BACKUP_DIR / f"trexbites-respaldo-{now.strftime('%Y-%m-%d')}.zip"
    target.write_bytes(data)
    for old in sorted(AUTO_BACKUP_DIR.glob("trexbites-respaldo-*.zip"))[:-AUTO_BACKUP_KEEP]:
        old.unlink(missing_ok=True)
    return target


def list_auto_backups():
    if not AUTO_BACKUP_DIR.is_dir():
        return []
    return [{"name": f.name, "size": f.stat().st_size, "date": dt.datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes")}
            for f in sorted(AUTO_BACKUP_DIR.glob("trexbites-respaldo-*.zip"), reverse=True)]


def hash_kids_pin(pin):
    salt = secrets.token_hex(8)
    return f"{salt}${_hash_pin(pin, salt)}"


def check_kids_pin(settings, pin):
    stored = settings.get("kids_pin") or ""
    if "$" not in stored or not pin:
        return False
    salt, digest = stored.split("$", 1)
    return hmac.compare_digest(_hash_pin(str(pin), salt), digest)

# routes import everything from here, helpers starting with _ included
__all__ = [n for n in dir() if not n.startswith('__')]

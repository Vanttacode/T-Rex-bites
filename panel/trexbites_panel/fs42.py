"""Small client for the FieldStation42 web API running on the same machine."""

import asyncio
import json
import logging
from pathlib import Path
from urllib.parse import quote

import httpx

log = logging.getLogger("trexbites.fs42")

REMOTE_ACTIONS = {
    "up": ("GET", "/player/channels/up"),
    "down": ("GET", "/player/channels/down"),
    "guide": ("POST", "/player/channels/guide"),
    "volume_up": ("POST", "/player/volume/up"),
    "volume_down": ("POST", "/player/volume/down"),
    "mute": ("POST", "/player/volume/mute"),
    # videos with several languages or subtitles
    "audio": ("POST", "/player/mpv/cycle-audio"),
    "subtitles": ("POST", "/player/mpv/cycle-subtitles"),
}

TASK_TIMEOUT = 60 * 60
POLL_SECONDS = 3
REBUILD_DELAY = 5
# group changes: refresh once nothing changed for BATCH_DELAY seconds
BATCH_DELAY = 20
BATCH_MAX_WAIT = 120


class FS42Error(Exception):
    pass


LANGUAGES = {
    "es": "Español", "spa": "Español", "en": "Inglés", "eng": "Inglés", "pt": "Portugués", "por": "Portugués",
    "fr": "Francés", "fre": "Francés", "fra": "Francés", "it": "Italiano", "ita": "Italiano",
    "de": "Alemán", "ger": "Alemán", "deu": "Alemán", "ja": "Japonés", "jpn": "Japonés",
    "ko": "Coreano", "kor": "Coreano", "zh": "Chino", "chi": "Chino", "zho": "Chino",
    "ru": "Ruso", "rus": "Ruso", "ca": "Catalán", "cat": "Catalán",
}


def track_name(track, tracks):
    """How the remote and the TV call an audio or subtitle track."""
    lang = str(track.get("lang") or "").lower()
    name = LANGUAGES.get(lang) or LANGUAGES.get(lang.split("-")[0])
    title = str(track.get("title") or "").strip()
    if name and title and title.lower() not in name.lower() and name.lower() not in title.lower():
        name = f"{name} ({title[:30]})"
    name = name or title[:40] or (lang.upper() if lang and lang != "und" else "")
    position = f"{tracks.index(track) + 1} de {len(tracks)}"
    return f"{name} · {position}" if name else position


class FS42Client:

    def __init__(self, base_url, fs42_dir):
        self.base_url = base_url.rstrip("/")
        self.fs42_dir = Path(fs42_dir)
        self.rebuilds = {}
        self._dirty = set()
        self._batch_task = None
        self._batch_wait = BATCH_DELAY
        self._last_change = 0.0
        # command that refreshes channels without cutting the air (None: use the API)
        self.refresh_cmd = None
        self._restart_wanted = False
        self._restart_task = None
        # optional: restart the TV services without going through FieldStation42
        self.restart_fn = None

    def _api_key(self):
        # read on every call: FieldStation42 owns this file and may change the key
        try:
            conf = json.loads((self.fs42_dir / "confs" / "main_config.json").read_text(encoding="utf-8"))
            return conf.get("api_key") or None
        except (OSError, ValueError):
            return None

    async def request(self, method, path, timeout=10, body=None):
        headers = {}
        key = self._api_key()
        if key:
            headers["x-api-key"] = key
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=timeout) as client:
                resp = await client.request(method, path, headers=headers, json=body)
        except httpx.HTTPError as e:
            raise FS42Error(f"La tele no responde ({e.__class__.__name__}).") from e
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("detail") or ""
            except (ValueError, AttributeError):
                pass
            raise FS42Error(f"La tele respondió con error {resp.status_code}. {detail}".strip())
        try:
            return resp.json()
        except ValueError:
            return {}

    # ---------- the TV's video player (mpv), straight through its socket ----------

    async def mpv(self, *commands, timeout=3):
        """Send mpv JSON-IPC commands; returns the "data" of each answer.
        Raises FS42Error when the player is not there (TV off, guide on screen)."""
        sock = self.fs42_dir / "runtime" / "mpv.socket"
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_unix_connection(str(sock)), timeout)
        except (OSError, asyncio.TimeoutError) as e:
            raise FS42Error("La tele no está mostrando un video ahora.") from e
        answers = []
        try:
            for n, command in enumerate(commands, start=1):
                writer.write((json.dumps({"command": list(command), "request_id": n}) + "\n").encode())
                await writer.drain()
                while True:  # skip mpv's event messages until our answer
                    line = await asyncio.wait_for(reader.readline(), timeout)
                    if not line:
                        raise FS42Error("La tele no respondió.")
                    msg = json.loads(line)
                    if msg.get("request_id") == n:
                        answers.append(msg.get("data") if msg.get("error") == "success" else None)
                        break
        except (OSError, ValueError, asyncio.TimeoutError) as e:
            raise FS42Error("La tele no respondió.") from e
        finally:
            writer.close()
        return answers

    async def cycle_track(self, kind):
        """Next language ("audio") or subtitles ("sub", with an "off" step).
        Says on the TV and returns what is on now, in words."""
        (tracks,) = await self.mpv(["get_property", "track-list"])
        tracks = [t for t in tracks or [] if t.get("type") == kind]
        if kind == "audio" and len(tracks) < 2:
            text = "Este video tiene un solo idioma"
            await self.mpv(["show-text", text, 3000])
            return text
        if kind == "sub" and not tracks:
            text = "Este video no trae subtítulos"
            await self.mpv(["show-text", text, 3000])
            return text
        current = next((i for i, t in enumerate(tracks) if t.get("selected")), None)
        if kind == "audio":
            pick = tracks[((current or 0) + 1) % len(tracks)]
            await self.mpv(["set_property", "aid", pick["id"]])
            text = f"Idioma: {track_name(pick, tracks)}"
        elif current is not None and current + 1 >= len(tracks):
            await self.mpv(["set_property", "sid", "no"])
            text = "Subtítulos: apagados"
        else:
            pick = tracks[0 if current is None else current + 1]
            await self.mpv(["set_property", "sid", pick["id"]], ["set_property", "sub-visibility", True])
            text = f"Subtítulos: {track_name(pick, tracks)}"
        await self.mpv(["show-text", text, 3000])
        return text

    # ---------- remote control ----------

    async def remote(self, action, channel=None):
        if action == "channel":
            if channel is None or not 0 <= channel <= 999:
                raise ValueError("Número de canal inválido.")
            return await self.request("GET", f"/player/channels/{channel}")
        if action not in REMOTE_ACTIONS:
            raise ValueError("Botón desconocido.")
        if action in ("audio", "subtitles"):
            try:
                return {"message": await self.cycle_track("audio" if action == "audio" else "sub")}
            except FS42Error:
                # no socket (other FieldStation42 setups): let FieldStation42 do it, without words
                pass
        method, path = REMOTE_ACTIONS[action]
        return await self.request(method, path)

    async def status(self):
        return await self.request("GET", "/player/status")

    # ---------- channel configs (FieldStation42 validates and saves them) ----------

    async def create_station(self, conf):
        await self.request("POST", "/stations", body={"station_conf": conf}, timeout=30)

    async def update_station(self, network_name, conf):
        await self.request("PUT", f"/stations/{quote(network_name)}", body={"station_conf": conf}, timeout=30)

    async def delete_station(self, network_name):
        await self.request("DELETE", f"/stations/{quote(network_name)}", timeout=30)

    # ---------- rebuilding schedules ----------

    async def _run_task(self, start_path, status_path):
        started = await self.request("POST", start_path, timeout=30)
        task_id = started.get("task_id")
        if not task_id:
            raise FS42Error(started.get("error") or "No se pudo iniciar la tarea.")
        waited = 0
        while waited < TASK_TIMEOUT:
            await asyncio.sleep(POLL_SECONDS)
            waited += POLL_SECONDS
            state = await self.request("GET", f"{status_path}/{task_id}")
            if state.get("status") == "done":
                return
            if state.get("status") == "error" or "error" in state:
                raise FS42Error((state.get("log") or state.get("error") or "Error")[-500:])
        raise FS42Error("La tarea tardó demasiado.")

    async def rebuild_channel(self, network_name):
        """Rescan a channel's videos, then rebuild its schedule from now on."""
        self.rebuilds[network_name] = {"status": "running", "detail": ""}
        try:
            name = quote(network_name)
            await self._run_task(f"/build/catalog/{name}", "/build/catalog/status")
            await self._run_task(f"/build/schedule/reset/{name}", "/build/schedule/reset/status")
            self.rebuilds[network_name] = {"status": "done", "detail": ""}
        except FS42Error as e:
            log.warning("rebuild of %s failed: %s", network_name, e)
            self.rebuilds[network_name] = {"status": "error", "detail": str(e)}

    def _busy(self):
        """True while a batch of refreshes is waiting or running."""
        try:
            current = asyncio.current_task()
        except RuntimeError:
            current = None
        task = self._batch_task
        return bool(task and not task.done() and task is not current)

    async def refresh_channels(self, names):
        """Rescan videos and rebuild the schedule after the program on the air,
        for several channels in one go (see system/trexbites-refresh.py)."""
        for name in names:
            self.rebuilds[name] = {"status": "running", "detail": ""}
        if not self.refresh_cmd:
            for name in names:  # development: FieldStation42's own (cutting) rebuild
                await self.rebuild_channel(name)
            return
        try:
            proc = await asyncio.create_subprocess_exec(
                *self.refresh_cmd, *names, cwd=str(self.fs42_dir),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            out, err = await asyncio.wait_for(proc.communicate(), timeout=TASK_TIMEOUT)
        except (OSError, asyncio.TimeoutError) as e:
            for name in names:
                self.rebuilds[name] = {"status": "error", "detail": f"No se pudo actualizar: {e}"}
            return
        reported = set()
        for line in out.decode(errors="replace").splitlines():
            try:
                item = json.loads(line)
            except ValueError:
                continue
            name = item.get("name")
            reported.add(name)
            self.rebuilds[name] = ({"status": "done", "detail": ""} if item.get("ok")
                                   else {"status": "error", "detail": item.get("error") or "Error"})
        for name in names:
            if name not in reported:
                tail = err.decode(errors="replace").strip().splitlines()[-3:]
                self.rebuilds[name] = {"status": "error", "detail": " ".join(tail) or "Error desconocido"}
        for name in names:
            if self.rebuilds[name]["status"] == "error":
                log.warning("refresh of %s failed: %s", name, self.rebuilds[name]["detail"])

    def schedule_rebuild(self, network_name, restart=False, delay=None):
        """Refresh a channel soon. Changes are grouped: the refresh runs once
        nothing changed for a little while (uploading 20 videos = 1 refresh).

        restart=True also restarts the player afterwards: it only learns about
        new, deleted or renumbered channels when it starts."""
        if restart:
            self._restart_wanted = True
        self._dirty.add(network_name)
        self.rebuilds[network_name] = {"status": "waiting", "detail": ""}
        self._last_change = asyncio.get_running_loop().time()
        wait = BATCH_DELAY if delay is None else delay
        self._batch_wait = min(self._batch_wait, wait) if self._batch_task and not self._batch_task.done() else wait
        if self._batch_task and not self._batch_task.done():
            return

        async def batch():
            loop = asyncio.get_running_loop()
            first = loop.time()
            while self._dirty:
                # wait for a quiet moment, but never more than BATCH_MAX_WAIT
                while (loop.time() - self._last_change < self._batch_wait
                       and loop.time() - first < BATCH_MAX_WAIT):
                    await asyncio.sleep(1)
                names = sorted(self._dirty)
                self._dirty.clear()
                await self.refresh_channels(names)
                first = loop.time()
            self._maybe_restart()

        self._batch_task = asyncio.get_running_loop().create_task(batch())

    def schedule_restart(self):
        self._restart_wanted = True
        if not self._busy():
            self._maybe_restart()

    def _maybe_restart(self):
        if not self._restart_wanted or self._busy():
            return
        if self._restart_task and not self._restart_task.done():
            return
        self._restart_wanted = False

        async def restart():
            await asyncio.sleep(REBUILD_DELAY)
            if self._busy():
                self._restart_wanted = True
                return
            try:
                if self.restart_fn:
                    await asyncio.to_thread(self.restart_fn)
                else:
                    await self.request("POST", "/manage/restart", timeout=30)
                self.rebuilds["_player"] = {"status": "done", "detail": ""}
            except (FS42Error, RuntimeError, OSError) as e:
                log.warning("player restart failed: %s", e)
                self.rebuilds["_player"] = {"status": "error", "detail": str(e)}

        self.rebuilds["_player"] = {"status": "waiting", "detail": ""}
        self._restart_task = asyncio.get_running_loop().create_task(restart())

"""Talks to the T-Rex Bites server about this box's license (see licencia.py).

- Not activated (or still in the grace period of a box sold before activation
  existed): asks the server every minute for a while, then every few hours,
  until T-Rex Bites activates the box in T-Rex Estudio.
- Activated: once a night, checks it is still valid and picks up changes made
  in T-Rex Estudio (a Pro level, more channels). A cancelled license is removed
  and the TV stops.

The server only gets the box's code, the hashed network card ids, the license
serial and the software version: nothing about what is watched.
"""

import datetime as dt
import json
import logging
import os
import re
import time
from pathlib import Path

import httpx

from . import licencia

log = logging.getLogger("trexbites.activacion")

DEFAULT_SERVER = "https://trexbites.vercel.app"
FAST_EVERY = 60          # seconds between questions right after start / "revisar ahora"
FAST_FOR = 30 * 60       # how long it asks that often
SLOW_EVERY = 3 * 3600
CHECK_HOURS = range(1, 6)  # the nightly check of an activated box


def server_url(trex_conf):
    try:
        for line in Path(trex_conf).read_text().splitlines():
            m = re.match(r'\s*TREX_SERVIDOR="(https://[^"\s]+)"', line)
            if m:
                return m.group(1).rstrip("/")
    except OSError:
        pass
    return DEFAULT_SERVER


class Activation:

    def __init__(self, server, version="", license_file=None, grace_file=None, status_file=None,
                 post=None, hw=None, public_key=licencia.PUBLIC_KEY):
        self.server = server
        self.version = version
        self.license_file = Path(license_file or licencia.LICENSE_FILE)
        self.grace_file = Path(grace_file or licencia.GRACE_FILE)
        self.status_file = Path(status_file or (self.license_file.parent / "activacion.json"))
        self.public_key = public_key
        self._post = post or self._post_json
        self._hw = hw
        self._cache = None
        self._cache_key = None
        self.fast_until = time.monotonic() + FAST_FOR
        self.next_ask = 0.0
        self.checked_day = None
        self.message = ""
        self.online = None

    # ---------- this box ----------

    @property
    def hw(self):
        if self._hw is None:
            self._hw = licencia.hardware_ids()
        return self._hw

    def _mtime(self, path):
        try:
            return path.stat().st_mtime_ns
        except OSError:
            return None

    def status(self):
        """licencia.status(), re-read only when the files change (or the day does)."""
        key = (self._mtime(self.license_file), self._mtime(self.grace_file), dt.date.today())
        if self._cache is None or key != self._cache_key:
            self._cache = licencia.status(self.hw, license_file=self.license_file,
                                          grace_file=self.grace_file, public_key=self.public_key)
            self._cache_key = key
        return self._cache

    def public(self):
        info = self.status()
        out = {k: info.get(k) for k in ("estado", "codigo", "serial", "canales", "nivel", "hasta")}
        out["mensaje"] = self.message
        out["conectada"] = self.online
        return out

    def ask_soon(self):
        """"Ya me activaron": ask every minute again for a while."""
        self.fast_until = time.monotonic() + FAST_FOR
        self.next_ask = 0.0

    # ---------- server ----------

    async def _post_json(self, path, body):
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(self.server + path, json=body)
            if r.status_code >= 500:
                raise httpx.HTTPError(f"servidor {r.status_code}")
            return r.json()

    def _accept(self, lic):
        """Keep a license from the server if it is genuine and for this box."""
        if not isinstance(lic, dict) or not licencia.parse(lic, self.hw, self.public_key):
            return False
        current = None
        try:
            current = json.loads(self.license_file.read_text())
        except (OSError, ValueError):
            pass
        if current != lic:
            licencia.save(lic, self.license_file)
        return True

    def _write_status(self):
        try:
            tmp = self.status_file.with_name(self.status_file.name + ".tmp")
            tmp.write_text(json.dumps({"mensaje": self.message, "conectada": self.online,
                                       "codigo": self.status()["codigo"]}))
            os.replace(tmp, self.status_file)
        except OSError:
            pass

    async def ask(self, legacy=False):
        """Not activated yet: has T-Rex Bites activated this box? Returns the new estado."""
        try:
            answer = await self._post("/api/tele/pedir", {
                "codigo": self.status()["codigo"], "hw": self.hw, "version": self.version, "existente": legacy,
            })
            self.online = True
        except (httpx.HTTPError, ValueError, OSError) as e:
            self.online = False
            log.info("activation server not reachable: %s", e)
            self._write_status()
            return self.status()["estado"]
        if isinstance(answer, dict) and answer.get("estado") == "activa" and self._accept(answer.get("licencia")):
            self.message = "¡Tele activada!"
            log.info("activated")
        else:
            self.message = str((answer or {}).get("mensaje") or "Esperando la activación… empieza sola apenas esté lista.")
        self._write_status()
        return self.status()["estado"]

    async def check(self):
        """Activated: still valid? Picks up changes (Pro level, more channels) or a cancellation."""
        info = self.status()
        try:
            answer = await self._post("/api/tele/estado", {"serial": info["serial"], "hw": self.hw, "version": self.version})
            self.online = True
        except (httpx.HTTPError, ValueError, OSError) as e:
            self.online = False
            log.info("activation server not reachable: %s", e)
            return None  # offline is fine: the license keeps working
        estado = (answer or {}).get("estado")
        if estado == "activa":
            self._accept(answer.get("licencia"))
        elif estado == "anulada":
            licencia.remove(self.license_file)
            self.message = "La licencia de esta tele fue anulada."
            self._write_status()
        return estado

    async def tick(self, now=None):
        """Called by the panel's loop. Returns "anulada" / "activada" when that just happened."""
        now = now or dt.datetime.now()
        before = self.status()["estado"]
        if before == "activa":
            if now.hour in CHECK_HOURS and self.checked_day != now.date():
                self.checked_day = now.date()
                if await self.check() == "anulada":
                    return "anulada"
            return None
        mono = time.monotonic()
        if mono < self.next_ask:
            return None
        self.next_ask = mono + (FAST_EVERY if mono < self.fast_until else SLOW_EVERY)
        if await self.ask(legacy=before == "gracia") == "activa":
            return "activada"
        return None

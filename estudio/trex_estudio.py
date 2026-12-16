#!/usr/bin/env python3
"""T-Rex Estudio: the T-Rex Bites team's own program (Windows and Linux).

- Teles: every T-Rex Bites sold. Activate a new one with the code its screen
  shows, change a client's level or channels, or cancel a license.
- T-REX BITES TV: build the week's programming from a folder of videos (one
  sub-folder per program) and publish it. Every TV picks it up at night.

It runs a small web page on this computer only (http://127.0.0.1) and opens it
in the browser. Standard library only, so PyInstaller makes one file of it.
Settings live in ~/.trexestudio/ (the admin key and the GitHub token never
leave this computer except to the T-Rex Bites server and GitHub).
"""

import datetime as dt
import hashlib
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.0.0"
HOME = Path(os.environ.get("TREX_ESTUDIO_HOME", Path.home() / ".trexestudio"))
CONFIG = HOME / "config.json"
GRID = HOME / "grilla.json"
HASHES = HOME / "huellas.json"
DEFAULTS = {"servidor": "https://trexbites.vercel.app", "clave": "", "github_token": "",
            "repo": "Vanttacode/T-Rex-bites", "carpeta": ""}
RELEASE_TAG = "trexbites-tv"
FEED_NAME = "programacion.json"
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov", ".avi")
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
SECRETS = ("clave", "github_token")


def resource(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


# ---------- settings ----------

def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def store(path, data):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    if path == CONFIG and os.name != "nt":
        os.chmod(path, 0o600)


def config():
    return {**DEFAULTS, **load(CONFIG, {})}


def public_config():
    c = config()
    out = {k: v for k, v in c.items() if k not in SECRETS}
    out.update({f"{k}_guardada": bool(c[k]) for k in SECRETS})
    return out


class Problem(Exception):
    """Shown to the person as is."""


# ---------- HTTP ----------

def http_json(method, url, body=None, headers=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/json", "User-Agent": "TRexEstudio/" + VERSION,
        **({"Content-Type": "application/json"} if data else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}")
        except ValueError:
            detail = {}
        raise Problem(detail.get("error") or detail.get("message") or f"Error {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Problem(f"Sin conexión: {e}") from e


def server(method, path, body=None):
    c = config()
    if not c["clave"]:
        raise Problem("Primero guarda la clave de administración en Ajustes.")
    return http_json(method, c["servidor"].rstrip("/") + path, body, {"Authorization": "Bearer " + c["clave"]})


def github(method, path, body=None, base="https://api.github.com", raw=None, headers=None, timeout=60):
    c = config()
    if not c["github_token"]:
        raise Problem("Primero guarda el token de GitHub en Ajustes.")
    h = {"Authorization": "Bearer " + c["github_token"], "X-GitHub-Api-Version": "2022-11-28",
         "Accept": "application/vnd.github+json", **(headers or {})}
    if raw is None:
        return http_json(method, base + path, body, h, timeout)
    req = urllib.request.Request(base + path, data=raw, method=method,
                                 headers={**h, "User-Agent": "TRexEstudio/" + VERSION})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise Problem(f"GitHub no aceptó el archivo (error {e.code}).") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Problem(f"Sin conexión con GitHub: {e}") from e


# ---------- the videos folder ----------

def asset_name(tag, file):
    return f"{tag}--{re.sub(r'[^A-Za-z0-9._-]', '_', file)}"


def programs():
    """Sub-folders of the videos folder: the channel's programs."""
    folder = Path(config()["carpeta"] or "")
    if not str(folder) or not folder.is_dir():
        return {"carpeta": str(folder), "ok": False, "programas": []}
    out = []
    for sub in sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")):
        videos = sorted(f for f in sub.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS)
        out.append({"tag": sub.name, "valido": bool(SLUG.fullmatch(sub.name)), "videos": len(videos),
                    "bytes": sum(f.stat().st_size for f in videos)})
    return {"carpeta": str(folder), "ok": True, "programas": out}


def sha256(path, cache):
    st = path.stat()
    key = str(path)
    hit = cache.get(key)
    if hit and hit["size"] == st.st_size and hit["mtime"] == st.st_mtime:
        return hit["sha256"]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    cache[key] = {"size": st.st_size, "mtime": st.st_mtime, "sha256": h.hexdigest()}
    return cache[key]["sha256"]


def build_feed(grid, repo, progress=lambda m: None):
    """programacion.json for the week in `grid`, plus the local file of each video."""
    folder = Path(config()["carpeta"] or "")
    used = sorted({t for day in DAYS for b in grid.get(day, []) if b.get("kind") != "signoff" for t in b.get("tags", [])})
    if not used:
        raise Problem("La grilla no tiene ningún programa.")
    cache = load(HASHES, {})
    videos, files = [], {}
    for tag in used:
        if not SLUG.fullmatch(tag):
            raise Problem(f"La carpeta \"{tag}\" tiene que llamarse solo con minúsculas, números o guiones.")
        sub = folder / tag
        found = sorted(f for f in sub.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS) if sub.is_dir() else []
        if not found:
            raise Problem(f"La carpeta \"{tag}\" no tiene videos.")
        for f in found:
            progress(f"Revisando {tag}/{f.name}…")
            name = asset_name(tag, f.name)[len(tag) + 2:]
            asset = asset_name(tag, f.name)
            videos.append({"tag": tag, "file": name, "sha256": sha256(f, cache), "size": f.stat().st_size,
                           "url": f"https://github.com/{repo}/releases/download/{RELEASE_TAG}/{asset}"})
            files[asset] = f
    store(HASHES, cache)
    week = {}
    for day in DAYS:
        week[day] = []
        for b in grid.get(day, []):
            if b.get("kind") == "signoff":
                week[day].append({"start": int(b["start"]), "kind": "signoff"})
            else:
                week[day].append({"start": int(b["start"]), "end": int(b["end"]), "tags": list(b["tags"]),
                                  "mode": "sequential" if b.get("mode") == "sequential" else "random"})
    now = dt.datetime.now()
    iso = now.isocalendar()
    feed = {"version": f"{iso[0]}-W{iso[1]:02d}-{now:%m%d%H%M}", "videos": videos, "week": week}
    return feed, files


def check_grid(grid):
    if not isinstance(grid, dict):
        raise Problem("Grilla inválida.")
    clean = {}
    for day in DAYS:
        blocks = []
        for b in grid.get(day) or []:
            try:
                start = int(b["start"])
                if b.get("kind") == "signoff":
                    if not 0 <= start <= 23:
                        raise ValueError
                    blocks.append({"start": start, "kind": "signoff"})
                    continue
                end = int(b["end"])
                tags = [str(t) for t in b.get("tags") or []]
                if not (0 <= start < end <= 24) or not tags:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                raise Problem("Revisa la grilla: cada bloque necesita hora de inicio, de término y un programa.")
            blocks.append({"start": start, "end": end, "tags": tags, "mode": b.get("mode", "random")})
        blocks.sort(key=lambda b: b["start"])
        clean[day] = blocks
    return clean


# ---------- publishing ----------

JOB = {"estado": "listo", "mensaje": "", "version": None}
JOB_LOCK = threading.Lock()


def publish():
    def say(msg):
        JOB["mensaje"] = msg

    try:
        repo = config()["repo"]
        grid = check_grid(load(GRID, {}))
        feed, files = build_feed(grid, repo, say)
        say("Buscando la publicación en GitHub…")
        try:
            release = github("GET", f"/repos/{repo}/releases/tags/{RELEASE_TAG}")
        except Problem:
            release = github("POST", f"/repos/{repo}/releases", {
                "tag_name": RELEASE_TAG, "name": "T-REX BITES TV (programación semanal)", "prerelease": True,
                "body": "Programación semanal del canal T-REX BITES TV. La publica T-Rex Estudio: no editar a mano."})
        assets = {a["name"]: a for a in github("GET", f"/repos/{repo}/releases/{release['id']}/assets?per_page=100")}
        page = 2
        while len(assets) == 100 * (page - 1):
            more = github("GET", f"/repos/{repo}/releases/{release['id']}/assets?per_page=100&page={page}")
            if not more:
                break
            assets.update({a["name"]: a for a in more})
            page += 1
        sizes = {v["url"].rsplit("/", 1)[1]: v["size"] for v in feed["videos"]}
        uploads = [n for n in files if n not in assets or assets[n]["size"] != sizes[n]]
        for i, name in enumerate(uploads, 1):
            if name in assets:
                github("DELETE", f"/repos/{repo}/releases/assets/{assets[name]['id']}")
            path = files[name]
            say(f"Subiendo video {i} de {len(uploads)}: {path.name} ({path.stat().st_size // 1_000_000} MB)…")
            with open(path, "rb") as f:
                github("POST", f"/repos/{repo}/releases/{release['id']}/assets?name={urllib.parse.quote(name)}",
                       raw=f, base="https://uploads.github.com", timeout=3600,
                       headers={"Content-Type": "application/octet-stream",
                                "Content-Length": str(path.stat().st_size)})
        say("Publicando la grilla…")
        if FEED_NAME in assets:
            github("DELETE", f"/repos/{repo}/releases/assets/{assets[FEED_NAME]['id']}")
        github("POST", f"/repos/{repo}/releases/{release['id']}/assets?name={FEED_NAME}",
               raw=json.dumps(feed, ensure_ascii=False).encode(), base="https://uploads.github.com",
               headers={"Content-Type": "application/json"})
        # videos no longer in the week: the TVs delete them, GitHub too
        for name, a in assets.items():
            if name != FEED_NAME and name not in files:
                github("DELETE", f"/repos/{repo}/releases/assets/{a['id']}")
        JOB.update(estado="listo", version=feed["version"],
                   mensaje=f"¡Publicada! Semana {feed['version']}: {len(feed['videos'])} videos "
                           f"({len(uploads)} nuevos). Las teles la reciben esta noche.")
    except Problem as e:
        JOB.update(estado="error", mensaje=str(e))
    except Exception as e:  # shown, never a crash
        JOB.update(estado="error", mensaje=f"Algo falló: {e}")


def choose_folder():
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        raise Problem("Escribe la ruta de la carpeta a mano.")
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.askdirectory(title="Carpeta de videos de T-REX BITES TV")
    root.destroy()
    return path


# ---------- the local page ----------

class Handler(BaseHTTPRequestHandler):
    server_version = "TRexEstudio"

    def log_message(self, *args):
        pass

    def _send(self, status, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}") if n else {}
        except ValueError:
            return {}

    def _local(self):
        # only this computer's browser (no other page or device)
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        return host in ("127.0.0.1", "localhost") and (not origin or urllib.parse.urlparse(origin).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self._send(403, {"error": "Solo desde este computador."})
        try:
            route = self.path.split("?")[0]
            if route == "/":
                return self._send(200, resource("estudio.html").read_bytes(), "text/html")
            if route == "/logo.png" and resource("logo.png").exists():
                return self._send(200, resource("logo.png").read_bytes(), "image/png")
            if route == "/api/config":
                return self._send(200, {**public_config(), "version": VERSION})
            if route == "/api/teles":
                return self._send(200, server("GET", "/api/admin/teles"))
            if route == "/api/programas":
                return self._send(200, programs())
            if route == "/api/grilla":
                return self._send(200, load(GRID, {d: [] for d in DAYS}))
            if route == "/api/publicar":
                return self._send(200, JOB)
            return self._send(404, {"error": "No existe."})
        except Problem as e:
            return self._send(400, {"error": str(e)})

    def do_POST(self):
        if not self._local():
            return self._send(403, {"error": "Solo desde este computador."})
        body = self._body()
        try:
            route = self.path.split("?")[0]
            if route == "/api/config":
                c = config()
                for k in DEFAULTS:
                    v = body.get(k)
                    if isinstance(v, str) and (v.strip() or k not in SECRETS):
                        c[k] = v.strip()
                store(CONFIG, c)
                return self._send(200, public_config())
            if route == "/api/activar":
                return self._send(200, server("POST", "/api/admin/activar", body))
            if route == "/api/tele":
                return self._send(200, server("POST", "/api/admin/tele", body))
            if route == "/api/elegir-carpeta":
                path = choose_folder()
                if path:
                    c = config()
                    c["carpeta"] = path
                    store(CONFIG, c)
                return self._send(200, programs())
            if route == "/api/grilla":
                grid = check_grid(body)
                store(GRID, grid)
                return self._send(200, grid)
            if route == "/api/publicar":
                with JOB_LOCK:
                    if JOB["estado"] == "publicando":
                        raise Problem("Ya se está publicando.")
                    JOB.update(estado="publicando", mensaje="Empezando…")
                threading.Thread(target=publish, daemon=True).start()
                return self._send(200, JOB)
            return self._send(404, {"error": "No existe."})
        except Problem as e:
            return self._send(400, {"error": str(e)})


def main():
    port = int(os.environ.get("TREX_ESTUDIO_PORT", "8765"))
    httpd = None
    for p in range(port, port + 20):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    if httpd is None:
        print("No se pudo abrir T-Rex Estudio (puertos ocupados).")
        return 1
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"T-Rex Estudio {VERSION} abierto en {url}\nCierra esta ventana para salir.")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

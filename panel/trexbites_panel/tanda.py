"""The commercial break ("la tanda"), shared by every channel.

catalog/biblioteca/_tanda/            the person's own commercials (uploaded in Comerciales)
catalog/biblioteca/_tanda/trexbites/  T-Rex Bites' ready-made commercials
catalog/_tanda_apagados/trexbites/    the same, while they are turned off

The music under the ready-made commercials and the break cortinillas ("Ya
volvemos", "A continuación") is T-Rex Bites' own, or an MP3 the person uploads.
Changing it makes those videos again here, with ffmpeg, in the background.
"""

import hashlib
import json
import logging
import os
import shutil
import subprocess
import threading
from pathlib import Path

log = logging.getLogger("trexbites.tanda")

TAG = "_tanda"
READY_DIR = "trexbites"
OFF_DIR = "_tanda_apagados"
MUSIC_NAME = "musica_tanda"     # + the uploaded file's extension, in the state folder
MUSIC_EXTENSIONS = (".mp3", ".m4a", ".ogg", ".wav")
STAMP = ".musica"
# the break cortinillas: (where in a channel's bumps folder, screen, file name)
BUMPERS = [("pre", "ya_volvemos.png", "_ya_volvemos_trexbites.mp4"),
           ("post", "a_continuacion.png", "_a_continuacion_trexbites.mp4")]
BUMPER_SECONDS = 5
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"


class Tanda:
    def __init__(self, fs42_dir, assets_dir, state_dir, bump_folders, on_change=None, runner=subprocess.run):
        self.catalog = Path(fs42_dir) / "catalog"
        self.assets = Path(assets_dir)          # /opt/trexbites/media
        self.state_dir = Path(state_dir)        # /var/lib/trexbites
        self.bump_folders = bump_folders        # callable -> [Path] channel cortinillas folders
        self.on_change = on_change              # called after new videos were made
        self._run = runner
        self._lock = threading.Lock()
        self.busy = False
        self.pending = False
        self.error = None

    # ---------- folders ----------

    @property
    def folder(self):
        return self.catalog / "biblioteca" / TAG

    @property
    def ready_on(self):
        return self.folder / READY_DIR

    @property
    def ready_off(self):
        return self.catalog / OFF_DIR / READY_DIR

    def ready_enabled(self):
        return not self.ready_off.is_dir() or self.ready_on.is_dir()

    def ready_folder(self):
        return self.ready_on if self.ready_enabled() else self.ready_off

    def ready_list(self):
        """T-Rex Bites' commercials, from the masters in /opt/trexbites/media/comerciales."""
        masters = self.assets / "comerciales"
        items = []
        for video in sorted(masters.glob("*.mp4")) if masters.is_dir() else []:
            meta = {}
            try:
                meta = json.loads(video.with_suffix(".json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            items.append({"file": video.name, "title": meta.get("title") or video.stem.replace("_", " ").capitalize(),
                          "seconds": meta.get("seconds"), "about": meta.get("about")})
        return items

    def set_ready(self, enabled):
        """Turn T-Rex Bites' commercials on or off. Off, the break needs at least
        one commercial of the person's: the caller checks."""
        with self._lock:
            src, dst = (self.ready_off, self.ready_on) if enabled else (self.ready_on, self.ready_off)
            if src.is_dir() and not dst.is_dir():
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dst)

    def own_videos(self, extensions):
        if not self.folder.is_dir():
            return []
        return [p for p in self.folder.iterdir() if p.is_file() and p.suffix.lower() in extensions]

    # ---------- music ----------

    def custom_music(self):
        for ext in MUSIC_EXTENSIONS:
            path = self.state_dir / f"{MUSIC_NAME}{ext}"
            if path.is_file():
                return path
        return None

    def music_info(self):
        custom = self.custom_music()
        name = None
        if custom:
            try:
                name = (self.state_dir / f"{MUSIC_NAME}.nombre").read_text(encoding="utf-8").strip() or None
            except OSError:
                pass
        return {"custom": custom is not None, "busy": self.busy or self.pending, "name": name or ("Tu música" if custom else "Música de T-Rex Bites")}

    def set_music(self, data, filename):
        suffix = Path(filename or "").suffix.lower()
        if suffix not in MUSIC_EXTENSIONS:
            raise ValueError("La música debe ser un archivo MP3, M4A, OGG o WAV.")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        for ext in MUSIC_EXTENSIONS:
            (self.state_dir / f"{MUSIC_NAME}{ext}").unlink(missing_ok=True)
        tmp = self.state_dir / f"{MUSIC_NAME}.subiendo"
        tmp.write_bytes(data)
        os.replace(tmp, self.state_dir / f"{MUSIC_NAME}{suffix}")
        (self.state_dir / f"{MUSIC_NAME}.nombre").write_text(Path(filename).stem[:60], encoding="utf-8")

    def reset_music(self):
        for ext in MUSIC_EXTENSIONS + (".nombre",):
            (self.state_dir / f"{MUSIC_NAME}{ext}").unlink(missing_ok=True)

    def _music_for(self, kind):
        """The track under a commercial ("comercial") or a cortinilla ("tanda")."""
        return self.custom_music() or self.assets / "musica" / f"{kind}.flac"

    def stamp(self):
        """What the made videos depend on: the music and the masters."""
        h = hashlib.sha1()
        custom = self.custom_music()
        if custom:
            st = custom.stat()
            h.update(f"{custom.name}|{st.st_size}|{int(st.st_mtime)}".encode())
        for path in sorted((self.assets / "comerciales").glob("*")) if (self.assets / "comerciales").is_dir() else []:
            h.update(f"{path.name}|{path.stat().st_size}".encode())
        for _, screen, _ in BUMPERS:
            p = self.assets / screen
            if p.is_file():
                h.update(f"{screen}|{p.stat().st_size}".encode())
        return h.hexdigest()

    # ---------- making the videos ----------

    def _ffmpeg(self, cmd):
        result = self._run(["nice", "-n", "15", "ffmpeg", "-hide_banner", "-nostdin", "-y", "-v", "error", *cmd],
                           capture_output=True, text=True, timeout=900)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or "ffmpeg falló").strip()[-300:])

    def _seconds(self, video):
        result = self._run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        try:
            return float(result.stdout.strip())
        except (TypeError, ValueError):
            return 12.0

    def make_commercial(self, master, out):
        """The commercial's picture, its effects and the music under them."""
        tmp = out.with_name(out.stem + ".nuevo.mp4")
        if self.custom_music() is None:
            shutil.copyfile(master, tmp)  # the master already has T-Rex Bites' music
            os.replace(tmp, out)
            return
        fx = master.with_suffix(".fx.flac")
        music = self._music_for("comercial")
        end = max(1.0, self._seconds(master) - 0.8)
        inputs = ["-i", str(master), "-stream_loop", "-1", "-i", str(music)]
        if fx.is_file():
            inputs += ["-i", str(fx)]
            audio = (f"[1:a]volume=0.55,afade=out:st={end:.2f}:d=0.8[m];[2:a]volume=0.9[f];"
                     f"[m][f]amix=inputs=2:duration=longest:normalize=0,{LOUDNORM}[a]")
        else:
            audio = f"[1:a]afade=out:st={end:.2f}:d=0.8,{LOUDNORM}[a]"
        self._ffmpeg([*inputs, "-filter_complex", audio, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                      "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
                      "-f", "mp4", str(tmp)])
        os.replace(tmp, out)

    def make_bumper(self, screen, out):
        tmp = out.with_name(out.stem + ".nuevo.mp4")
        s = BUMPER_SECONDS
        self._ffmpeg(["-loop", "1", "-framerate", "25", "-i", str(self.assets / screen),
                      "-stream_loop", "-1", "-i", str(self._music_for("tanda")),
                      "-filter_complex", f"[0:v]scale=1280:720,format=yuv420p,fade=in:d=0.3,fade=out:st={s - 0.4}:d=0.4[v];"
                      f"[1:a]afade=in:d=0.2,afade=out:st={s - 0.8}:d=0.8,{LOUDNORM}[a]",
                      "-map", "[v]", "-map", "[a]", "-t", str(s), "-c:v", "libx264", "-preset", "veryfast",
                      "-tune", "stillimage", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
                      "-movflags", "+faststart", "-f", "mp4", str(tmp)])
        os.replace(tmp, out)

    def sync(self, force=False):
        """Make the ready-made commercials and the break cortinillas with the
        current music, when it changed (or when force). Returns True if it made any."""
        if shutil.which("ffmpeg") is None or not (self.assets / "musica").is_dir():
            return False
        with self._lock:
            if self.busy:
                return False
            self.busy = True
        try:
            stamp = self.stamp()
            stamp_file = self.state_dir / "tanda.firma"
            if not force and stamp_file.is_file() and stamp_file.read_text().strip() == stamp:
                return False
            ready = self.ready_folder()
            ready.mkdir(parents=True, exist_ok=True)
            for master in sorted((self.assets / "comerciales").glob("*.mp4")):
                self.make_commercial(master, ready / master.name)
            made = {}
            for where, screen, name in BUMPERS:
                if (self.assets / screen).is_file():
                    out = self.state_dir / name
                    self.make_bumper(screen, out)
                    made[where] = (out, name)
            for folder in self.bump_folders():
                for where, (src, name) in made.items():
                    target = folder / where / name
                    # only the sample cortinillas: what the person uploaded stays
                    if target.is_file() or not (folder / where).is_dir() or not any((folder / where).iterdir()):
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src, target)
            stamp_file.write_text(stamp + "\n")
            self.error = None
            if self.on_change:
                self.on_change()
            return True
        except Exception as e:  # keep the old videos; say what failed
            log.exception("could not make the break videos")
            self.error = str(e)[:200]
            return False
        finally:
            with self._lock:
                self.busy = False
                self.pending = False

    def sync_later(self, force=False):
        self.pending = True
        threading.Thread(target=self.sync, kwargs={"force": force}, name="tanda", daemon=True).start()

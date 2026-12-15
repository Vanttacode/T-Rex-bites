"""'A continuación': the short clip that opens each block of a channel. The
illustrated TV plays bits of the program that comes next, with its name below.

One clip per library tag (category or program), made in the background with
ffmpeg and refreshed when that tag's videos change. FieldStation42 plays it
as the block's start bump (see channels.next_bump_ref).
"""

import hashlib
import json
import logging
import os
import random
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

log = logging.getLogger("trexbites.nextup")

CLIP_NAME = "a_continuacion.mp4"
STAMP_NAME = ".firma"
# bump the version to make every clip again (new look)
VERSION = 1
BITS = 4          # bits of the program
BIT_SECONDS = 2   # each
SECONDS = BITS * BIT_SECONDS
W, H = 1280, 720
SCALE = W / 1920  # the frame and its box are drawn at 1920x1080


def fit_even(value):
    return max(2, int(value) // 2 * 2)


def pick_bits(videos, rnd=None):
    """[(path, start second)]: BITS bits spread over the videos (a single
    video gives all of them, from different moments)."""
    rnd = rnd or random.Random()
    usable = [(p, d) for p, d in videos if d and d > BIT_SECONDS * 3]
    if not usable:
        return []
    rnd.shuffle(usable)
    chosen = [usable[i % len(usable)] for i in range(BITS)]
    bits = []
    for n, (path, duration) in enumerate(chosen):
        # skip the intro and the credits; repeated videos take later moments
        low, high = duration * 0.15, max(duration * 0.15, duration * 0.75 - BIT_SECONDS)
        part = (n // len(usable)) / max(1, (BITS + len(usable) - 1) // len(usable))
        start = low + (high - low) * (part + rnd.random() / BITS)
        bits.append((path, round(min(start, duration - BIT_SECONDS - 1), 2)))
    return bits


def ffmpeg_command(bits, has_audio, frame, box, label_file, font, out):
    """One ffmpeg call: the bits in the TV's screen, the frame on top, the name below."""
    bx, by = fit_even(box["x"] * SCALE), fit_even(box["y"] * SCALE)
    bw, bh = fit_even(box["w"] * SCALE + 4), fit_even(box["h"] * SCALE + 4)
    cmd = ["nice", "-n", "15", "ffmpeg", "-hide_banner", "-nostdin", "-y"]
    for path, start in bits:
        cmd += ["-ss", str(start), "-t", str(BIT_SECONDS), "-i", str(path)]
    cmd += ["-loop", "1", "-t", str(SECONDS), "-i", str(frame)]
    n = len(bits)
    parts = []
    for i in range(n):
        parts.append(f"[{i}:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
                     f"setsar=1,fps=30,format=yuv420p,trim=duration={BIT_SECONDS},setpts=PTS-STARTPTS[v{i}]")
        if has_audio[i]:
            parts.append(f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                         f"atrim=duration={BIT_SECONDS},asetpts=PTS-STARTPTS,apad=whole_dur={BIT_SECONDS}[a{i}]")
        else:
            parts.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={BIT_SECONDS}[a{i}]")
    parts.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[mv][ma]")
    parts.append(f"color=c=0x1e3354:s={W}x{H}:r=30:d={SECONDS}[bg]")
    parts.append(f"[{n}:v]scale={W}:{H},format=rgba[fr]")
    text = (f",drawtext=textfile='{label_file}':fontfile='{font}':fontsize=40:fontcolor=0xf7c74a"
            f":box=1:boxcolor=0x1e3354:boxborderw=16:x={int(box['label_x'] * SCALE)}-tw/2"
            f":y={int(box['label_y'] * SCALE)}-th/2") if label_file else ""
    parts.append(f"[bg][mv]overlay={bx}:{by}:shortest=1[b1];[b1][fr]overlay=0:0:shortest=1{text},"
                 f"fade=in:d=0.3,fade=out:st={SECONDS - 0.4}:d=0.4,format=yuv420p[vout]")
    parts.append(f"[ma]volume=0.8,afade=in:d=0.3,afade=out:st={SECONDS - 0.5}:d=0.5[aout]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[vout]", "-map", "[aout]",
            "-t", str(SECONDS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-f", "mp4", str(out)]
    return cmd


def place_fallback(folder, fallback):
    """Until a program's own clip is made, its folder gets T-Rex Bites' generic
    "A continuación". FieldStation42 cannot build the schedule of a channel
    whose start bumps are all missing, so the folder must never be empty."""
    folder, clip = Path(folder), Path(folder) / CLIP_NAME
    if clip.is_file() or not fallback or not Path(fallback).is_file():
        return False
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (CLIP_NAME + ".nuevo")
    shutil.copyfile(fallback, tmp)
    os.replace(tmp, clip)
    return True


class NextUp:
    """Makes the "A continuación" clips, one at a time, in the background."""

    def __init__(self, fs42_dir, assets_dir, font, videos_of, label_of, info,
                 on_new=None, runner=subprocess.run):
        self.base = Path(fs42_dir) / "catalog"
        self.assets = Path(assets_dir)
        self.font = Path(font)
        self.videos_of = videos_of    # tag -> [Path]
        self.label_of = label_of      # tag -> text under the TV
        self.info = info              # media.MediaInfo
        self.on_new = on_new          # callable(tag) when a tag gets its first clip
        self._run = runner
        self._lock = threading.Lock()
        self._wanted = []
        self._wake = threading.Event()
        self._thread = None

    def folder(self, tag):
        from .channels import NEXT_DIR, next_folder_name
        return self.base / NEXT_DIR / next_folder_name(tag)

    def ready(self):
        return (self.assets / "a_continuacion_marco.png").is_file() and shutil.which("ffmpeg") is not None

    def request(self, tags):
        """Make (or refresh) these tags' clips soon."""
        with self._lock:
            for tag in tags:
                if tag not in self._wanted:
                    self._wanted.append(tag)
        self._wake.set()
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="a-continuacion", daemon=True)
            self._thread.start()

    def _loop(self):
        while True:
            self._wake.wait()
            with self._lock:
                tag = self._wanted.pop(0) if self._wanted else None
                if not self._wanted:
                    self._wake.clear()
            if tag is None:
                continue
            try:
                self.make(tag)
            except Exception:  # one bad video must not stop the rest
                log.exception("could not make the A continuación clip of %s", tag)

    def signature(self, tag, videos):
        names = sorted(f"{p.name}|{p.stat().st_size}" for p in videos if p.is_file())
        names.append(f"v{VERSION}|{self.label_of(tag)}")
        return hashlib.sha1("\n".join(names).encode()).hexdigest()

    def make(self, tag):
        """Returns the clip's path, or None when the tag has no videos yet."""
        folder = self.folder(tag)
        clip = folder / CLIP_NAME
        if not self.ready():
            return None
        videos = [p for p in self.videos_of(tag) if p.is_file()]
        sig = self.signature(tag, videos)
        stamp = folder / STAMP_NAME
        if clip.is_file() and stamp.is_file() and stamp.read_text().strip() == sig:
            return clip
        probed = []
        for path in videos:
            info = self.info.probe(path) or {}
            probed.append((path, info.get("duration"), bool(info.get("acodec"))))
        bits = pick_bits([(p, d) for p, d, _ in probed])
        if not bits:
            return None
        audio = {p: a for p, _, a in probed}
        box = json.loads((self.assets / "a_continuacion.json").read_text())
        font = self.font if self.font.is_file() else Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        folder.mkdir(parents=True, exist_ok=True)
        first = not stamp.is_file()  # the generic clip (no stamp) does not count
        with tempfile.TemporaryDirectory(prefix="a-continuacion-") as tmp:
            label = (self.label_of(tag) or "").strip()
            label_file = None
            if label:
                label_file = Path(tmp) / "nombre.txt"
                label_file.write_text(label[:40])
            out = Path(tmp) / CLIP_NAME
            cmd = ffmpeg_command(bits, [audio[p] for p, _ in bits], self.assets / "a_continuacion_marco.png",
                                 box, label_file, font, out)
            result = self._run(cmd, capture_output=True, text=True, timeout=600)
            if result.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
                raise RuntimeError((result.stderr or "ffmpeg falló").strip()[-300:])
            tmp_clip = folder / (CLIP_NAME + ".nuevo")
            shutil.copyfile(out, tmp_clip)
            os.replace(tmp_clip, clip)
        stamp.write_text(sig + "\n")
        log.info("A continuación ready for %s", tag)
        if first and self.on_new:
            self.on_new(tag)
        return clip

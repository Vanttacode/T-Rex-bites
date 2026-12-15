"""What every T-Rex Bites commercial shares: easing, sprites, the banner with
its words, the slow zoom on the background and the final encode.

A commercial (branding/comerciales/NN_name/make.py) gives its scenes and
sounds; this writes system/media/comerciales/<name>.mp4 (music + effects) and
<name>.fx.flac (effects only: the panel puts the chosen music under them).
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
import cutout  # noqa: E402
import musica  # noqa: E402

OUT = ROOT / "system" / "media" / "comerciales"
FONT = ROOT / "panel" / "static" / "fonts" / "fredoka-latin-700-normal.woff2"
LOGO = ROOT / "panel" / "static" / "brand" / "logo-vertical.png"
W, H, FPS = 1920, 1080, 30
NAVY = (30, 51, 84)
BANNER_WIDTH, BANNER_Y = 820, 912


# ---------- easing ----------

def clamp(t):
    return max(0.0, min(1.0, t))


def ease_out_back(t, s=1.70158):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def spring(t):
    t = clamp(t)
    return 1 - math.exp(-6 * t) * math.cos(10 * t)


def progress(frame, start, length):
    return (frame - start) / length


# ---------- sprites ----------

def cut(sheet, rows, cols, names, folder):
    folder.mkdir(exist_ok=True)
    for name, im in zip(names, cutout.grid(sheet, rows, cols)):
        im.save(folder / f"{name}.png")


def load(folder, name, height=None, width=None):
    im = Image.open(LOGO if name == "logo" else folder / f"{name}.png").convert("RGBA")
    if height:
        im = im.resize((round(im.width * height / im.height), height), Image.LANCZOS)
    elif width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    return im


def put(canvas, im, cx, cy, scale=1.0, angle=0.0, alpha=1.0):
    """Paste im centered at (cx, cy), scaled, turned and faded."""
    if scale <= 0.01 or alpha <= 0.01:
        return
    if scale != 1.0:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.BILINEAR)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1.0:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    canvas.alpha_composite(im, (round(cx - im.width / 2), round(cy - im.height / 2)))


# ---------- the banner and its words ----------

def banner_box(cintillo):
    """The cream space inside the banner, where the text goes."""
    a = np.asarray(cintillo).astype(int)
    cream = (a[..., 3] > 200) & (a[..., :3].min(axis=2) > 225)
    cols = np.flatnonzero(cream.sum(axis=0) > cream.shape[0] * 0.3)
    rows = np.flatnonzero(cream.sum(axis=1) > cream.shape[1] * 0.3)
    return cols.min(), rows.min(), cols.max(), rows.max()


def text_image(text, box_w, box_h):
    """The banner's words, as large as fit."""
    size = 74
    while size > 30:
        font = ImageFont.truetype(str(FONT), size)
        probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        l, t, r, b = (round(v) for v in probe.multiline_textbbox((0, 0), text, font=font, align="center", spacing=6))
        if r - l <= box_w * 0.92 and b - t <= box_h * 0.86:
            break
        size -= 2
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).multiline_text((4 - l, 4 - t), text, font=font, fill=NAVY, align="center", spacing=6)
    return im


class Banner:
    """The banner at the bottom: springs in at frame 10 and pops each new text in."""

    def __init__(self, cintillo, texts, y=BANNER_Y, trim=(0, 0, 0, 0)):
        """trim: pixels to keep the words away from, left/top/right/bottom (decorations over the cream)."""
        self.image = cintillo
        self.y = y
        box = banner_box(cintillo)
        self.box = tuple(int(v) for v in (box[0] + trim[0], box[1] + trim[1], box[2] - trim[2], box[3] - trim[3]))
        x0, y0, x1, y1 = self.box
        self.texts = texts
        self.words = [text_image(text, x1 - x0, y1 - y0) for _, text in texts]

    def draw(self, canvas, frame, dx=30):
        by = 1180 - (1180 - self.y) * spring(progress(frame, 10, 24))
        layer = self.image.copy()
        current = max(i for i, (f, _) in enumerate(self.texts) if frame >= f)
        f0 = self.texts[current][0]
        wscale = ease_out_back(progress(frame, f0 if current else 18, 8))
        x0, y0, x1, y1 = self.box
        put(layer, self.words[current], (x0 + x1) / 2, (y0 + y1) / 2, scale=max(0.01, wscale))
        put(canvas, layer, W / 2 + dx, by)


# ---------- background and ending ----------

def background(bg, frame, frames, zoom_to=1.06):
    """The background, zooming in slowly."""
    zoom = 1.0 + (zoom_to - 1.0) * frame / frames
    cw, ch = bg.width / zoom, bg.height / zoom
    x0, y0 = (bg.width - cw) / 2, (bg.height - ch) / 2
    return bg.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert("RGBA")


def fade_out(canvas, frame, frames, length=8):
    if frame >= frames - length:
        k = (frames - frame) / length
        canvas = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), canvas, k)
    return canvas


# ---------- output ----------

def encode(name, title, frames, render, fx, seconds=12, tune=1):
    """Write <name>.mp4 (music + effects, -16 LUFS like the rest of the TV) and <name>.fx.flac."""
    OUT.mkdir(parents=True, exist_ok=True)
    music = musica.comercial(seconds, tune)
    tmp = OUT / f"{name}.mix.wav"
    musica.save(OUT / f"{name}.fx.flac", musica.to_stereo(musica.normalize(fx, 0.7)))
    musica.save(tmp, musica.to_stereo(musica.normalize(music * 0.55 + fx * 0.8)))
    video = OUT / f"{name}.mp4"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", str(tmp), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-metadata", f"title=T-Rex Bites: {title}", "-movflags", "+faststart", "-shortest", str(video)],
        stdin=subprocess.PIPE)
    for frame in range(frames):
        enc.stdin.write(render(frame).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    tmp.unlink()
    print(video)


def preview(render, frames, out):
    """Four frames on one sheet, to check the layout without encoding."""
    sheet = Image.new("RGB", (W, H))
    for i, f in enumerate(frames[:4]):
        im = render(f).resize((W // 2, H // 2))
        sheet.paste(im, ((i % 2) * W // 2, (i // 2) * H // 2))
    sheet.save(out)
    print(out)

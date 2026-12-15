#!/usr/bin/env python3
"""Comercial 1 — "Manos limpias" (12 s, 1920x1080, 30 fps).

    python3 branding/comerciales/01_manos/make.py

Writes into system/media/comerciales/:
  manos_limpias.mp4        the commercial, with music and effects
  manos_limpias.fx.flac     the effects alone, so the panel can put other music under them
The sprites are cut from original/ (gray sheets) into sprites/ first.
"""
import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parents[1]))
import cutout  # noqa: E402
import musica  # noqa: E402

OUT = ROOT / "system" / "media" / "comerciales"
SPRITES = HERE / "sprites"
FONT = ROOT / "panel" / "static" / "fonts" / "fredoka-latin-700-normal.woff2"
LOGO = ROOT / "panel" / "static" / "brand" / "logo-vertical.png"
W, H, FPS, FRAMES = 1920, 1080, 30, 360
NAVY = (30, 51, 84)

POSES = ["pose_sucio", "pose_lavando", "pose_limpio", "pose_ok"]
PROPS = ["jabon", "burbujas", "microbio", "reloj", "destellos", "cintillo"]
TEXTS = [  # (from frame, text in the banner)
    (0, "¿Jugaste todo el día?"),
    (90, "¡Lava tus manos con jabón\npor 20 segundos!"),
    (240, "¡Adiós, microbios!"),
    (300, "¡Manos limpias\nantes de comer!"),
]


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

def cut_sprites():
    SPRITES.mkdir(exist_ok=True)
    for name, im in zip(POSES, cutout.grid(HERE / "original" / "trex_poses.png", 2, 2)):
        im.save(SPRITES / f"{name}.png")
    for name, im in zip(PROPS, cutout.grid(HERE / "original" / "props_lavado.png", 2, 3)):
        im.save(SPRITES / f"{name}.png")


def load(name, height=None, width=None):
    im = Image.open(SPRITES / f"{name}.png") if name != "logo" else Image.open(LOGO).convert("RGBA")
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


# ---------- the commercial ----------

def render(frame, S, bg, banner, words, box):
    t = frame / FPS
    # the bathroom, zooming in slowly
    zoom = 1.0 + 0.06 * frame / FRAMES
    cw, ch = bg.width / zoom, bg.height / zoom
    x0, y0 = (bg.width - cw) / 2, (bg.height - ch) / 2
    canvas = bg.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert("RGBA")

    # ---- scene 1: muddy hands (0-3 s)
    if frame < 96:
        p = ease_out_back(progress(frame, 0, 24))
        x = -400 + (680 + 400) * p
        shrink = 1 - clamp(progress(frame, 90, 6))
        put(canvas, S["pose_sucio"], x, 465, scale=shrink)
    # the germs: around the hands until they are washed away (frame 180)
    if frame < 196:
        gone = 1 - clamp(progress(frame, 180, 14)) ** 2
        come = ease_out_back(progress(frame, 18, 16))
        hx, hy = (680 + 130, 430) if frame < 96 else (820 - 80, 470)
        for i, (dx, dy, ph) in enumerate(((-190, -150, 0.0), (180, -60, 2.1))):
            bob = math.sin(t * 3 + ph) * 18
            put(canvas, S["microbio"], hx + dx, hy + dy + bob, scale=come * gone * (0.95 + 0.05 * math.sin(t * 5 + ph)),
                angle=math.sin(t * 2.5 + ph) * 10)

    # ---- scene 2: washing (3-8 s)
    if 90 <= frame < 246:
        pop = ease_out_back(progress(frame, 96, 10))
        out = 1 - clamp(progress(frame, 240, 6))
        sway = math.sin(t * 6) * 3
        put(canvas, S["pose_lavando"], 820, 465, scale=pop * out, angle=sway)
        # soap dispenser
        put(canvas, S["jabon"], 450, 560, scale=ease_out_back(progress(frame, 102, 16)) * out)
        # bubbles rising from the hands, again and again
        rnd = random.Random(7)
        for i in range(9):
            start = 104 + i * 15
            life = 45
            for k in range(4):
                b0 = start + k * 135
                if b0 <= frame < b0 + life and frame < 240:
                    q = (frame - b0) / life
                    bx = 700 + rnd.uniform(-120, 160) + math.sin(q * 6 + i) * 25
                    by = 470 - q * 360
                    put(canvas, S["burbujas_small"], bx, by, scale=0.35 + 0.5 * rnd.random(),
                        alpha=math.sin(q * math.pi) * 0.95)
        # the 20-second clock, ticking
        shake = math.sin(t * 40) * 4 if frame > 120 else 0
        put(canvas, S["reloj"], 1680, 190, scale=ease_out_back(progress(frame, 110, 14)) * out, angle=shake)

    # ---- scene 3: clean hands (8-10 s)
    if 240 <= frame < 306:
        jump = math.sin(math.pi * clamp(progress(frame, 242, 18))) * 70
        pulse_t = progress(frame, 244, 20)
        pulse = 0.5 + 0.7 * ease_out_back(min(pulse_t * 1.6, 1)) if pulse_t < 0.6 else 1.2 - 0.2 * clamp((pulse_t - 0.6) / 0.4)
        out = 1 - clamp(progress(frame, 300, 6))
        put(canvas, S["destellos"], 820, 380 - jump, scale=pulse * out, angle=t * 20, alpha=0.95)
        put(canvas, S["pose_limpio"], 820, 465 - jump, scale=ease_out_back(progress(frame, 240, 8)) * out)

    # ---- scene 4: thumbs up and the logo (10-12 s)
    if frame >= 300:
        put(canvas, S["pose_ok"], 720, 465, scale=ease_out_back(progress(frame, 300, 10)))
        put(canvas, S["logo"], 1340, 390, scale=spring(progress(frame, 306, 30)))

    # ---- the banner below, all along
    by = 1180 - (1180 - 912) * spring(progress(frame, 10, 24))
    layer = banner.copy()
    current = max(i for i, (f, _) in enumerate(TEXTS) if frame >= f)
    f0 = TEXTS[current][0]
    wscale = ease_out_back(progress(frame, f0 if current else 18, 8))
    x0, y0, x1, y1 = box
    put(layer, words[current], (x0 + x1) / 2, (y0 + y1) / 2, scale=max(0.01, wscale))
    put(canvas, layer, W / 2 + 30, by)

    # fade out at the very end
    if frame >= FRAMES - 8:
        k = (FRAMES - frame) / 8
        canvas = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), canvas, k)
    return canvas.convert("RGB")


def effects():
    """Bubbles while washing, a chime when the germs go, a sparkle at the end."""
    fx = np.zeros(int(musica.RATE * 12))
    musica.place(fx, musica.whoosh(), 0.05)
    musica.place(fx, musica.whoosh(), 3.1)
    rnd = random.Random(5)
    t = 3.4
    while t < 7.8:
        musica.place(fx, musica.pop(int(t * 100)), t)
        t += rnd.uniform(0.18, 0.4)
    musica.place(fx, musica.chime(), 6.0)   # germs gone
    musica.place(fx, musica.chime(), 8.0)   # clean hands
    musica.place(fx, musica.whoosh(), 10.05)
    return fx


def main():
    cut_sprites()
    S = {
        "pose_sucio": load("pose_sucio", height=520),
        "pose_lavando": load("pose_lavando", height=520),
        "pose_limpio": load("pose_limpio", height=520),
        "pose_ok": load("pose_ok", height=520),
        "jabon": load("jabon", height=320),
        "microbio": load("microbio", height=170),
        "burbujas_small": load("burbujas", height=150),
        "reloj": load("reloj", height=260),
        "destellos": load("destellos", height=640),
        "logo": load("logo", height=500),
    }
    banner = load("cintillo", width=820)
    box = banner_box(banner)
    words = [text_image(text, box[2] - box[0], box[3] - box[1]) for _, text in TEXTS]
    bg = Image.open(HERE / "original" / "bg_bano.jpg").convert("RGB")

    OUT.mkdir(parents=True, exist_ok=True)
    fx = effects()
    music = musica.comercial(12)
    tmp = OUT / "manos_limpias.mix.wav"
    musica.save(OUT / "manos_limpias.fx.flac", musica.to_stereo(musica.normalize(fx, 0.7)))
    musica.save(tmp, musica.to_stereo(musica.normalize(music * 0.55 + fx * 0.8)))

    video = OUT / "manos_limpias.mp4"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", str(tmp), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-metadata", "title=T-Rex Bites: Manos limpias", "-movflags", "+faststart", "-shortest", str(video)],
        stdin=subprocess.PIPE)
    for frame in range(FRAMES):
        enc.stdin.write(render(frame, S, bg, banner, words, box).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    tmp.unlink()
    print(video)


if __name__ == "__main__":
    if len(sys.argv) > 1:  # preview frames: make.py 45 150 270 330
        cut_sprites()
        main_frames = [int(a) for a in sys.argv[1:]]
        S = {k: load(k.replace("_small", ""), height=h) for k, h in (
            ("pose_sucio", 520), ("pose_lavando", 520), ("pose_limpio", 520), ("pose_ok", 520), ("jabon", 320),
            ("microbio", 170), ("burbujas_small", 150), ("reloj", 260), ("destellos", 640), ("logo", 500))}
        banner = load("cintillo", width=820)
        box = banner_box(banner)
        words = [text_image(text, box[2] - box[0], box[3] - box[1]) for _, text in TEXTS]
        bg = Image.open(HERE / "original" / "bg_bano.jpg").convert("RGB")
        sheet = Image.new("RGB", (W, H))
        for i, f in enumerate(main_frames[:4]):
            im = render(f, S, bg, banner, words, box).resize((W // 2, H // 2))
            sheet.paste(im, ((i % 2) * W // 2, (i // 2) * H // 2))
        sheet.save(HERE / "preview.png")
        print(HERE / "preview.png")
    else:
        main()

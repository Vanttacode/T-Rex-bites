#!/usr/bin/env python3
"""Comercial 1 — "Manos limpias" (12 s, 1920x1080, 30 fps).

    python3 branding/comerciales/01_manos/make.py

Writes into system/media/comerciales/:
  manos_limpias.mp4        the commercial, with music and effects
  manos_limpias.fx.flac     the effects alone, so the panel can put other music under them
The sprites are cut from original/ (gray sheets) into sprites/ first. Shared parts: ../comun.py.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from comun import (FPS, W, H, Banner, background, cut, ease_out_back, encode, fade_out, load,  # noqa: E402
                   musica, preview, progress, put, spring, clamp)

SPRITES = HERE / "sprites"
FRAMES = 360

POSES = ["pose_sucio", "pose_lavando", "pose_limpio", "pose_ok"]
PROPS = ["jabon", "burbujas", "microbio", "reloj", "destellos", "cintillo"]
TEXTS = [  # (from frame, text in the banner)
    (0, "¿Jugaste todo el día?"),
    (90, "¡Lava tus manos con jabón\npor 20 segundos!"),
    (240, "¡Adiós, microbios!"),
    (300, "¡Manos limpias\nantes de comer!"),
]


# ---------- the commercial ----------

def render(frame, S, bg, banner):
    t = frame / FPS
    canvas = background(bg, frame, FRAMES)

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
    banner.draw(canvas, frame)
    return fade_out(canvas, frame, FRAMES).convert("RGB")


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


def assets():
    cut(HERE / "original" / "trex_poses.png", 2, 2, POSES, SPRITES)
    cut(HERE / "original" / "props_lavado.png", 2, 3, PROPS, SPRITES)
    S = {k: load(SPRITES, k.replace("_small", ""), height=h) for k, h in (
        ("pose_sucio", 520), ("pose_lavando", 520), ("pose_limpio", 520), ("pose_ok", 520), ("jabon", 320),
        ("microbio", 170), ("burbujas_small", 150), ("reloj", 260), ("destellos", 640), ("logo", 500))}
    banner = Banner(load(SPRITES, "cintillo", width=820), TEXTS)
    bg = Image.open(HERE / "original" / "bg_bano.jpg").convert("RGB")
    return lambda frame: render(frame, S, bg, banner)


if __name__ == "__main__":
    draw = assets()
    if len(sys.argv) > 1:  # preview frames: make.py 45 150 270 330
        preview(draw, [int(a) for a in sys.argv[1:]], HERE / "preview.png")
    else:
        encode("manos_limpias", "Manos limpias", FRAMES, draw, effects())

#!/usr/bin/env python3
"""Comercial 4 — "A mover la cola" (12 s, 1920x1080, 30 fps).

    python3 branding/comerciales/04_actividad/make.py            the video
    python3 branding/comerciales/04_actividad/make.py 60 170 ... a preview sheet

Writes system/media/comerciales/mover_la_cola.mp4 and mover_la_cola.fx.flac.
The sprites are cut from original/ (gray sheets) into sprites/. Shared parts: ../comun.py.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from comun import (FPS, Banner, background, clamp, cut, ease_out_back, encode, fade_out, load,  # noqa: E402
                   musica, preview, progress, put, spring)

SPRITES = HERE / "sprites"
FRAMES = 360
Y = 465  # where the T-Rex stands (clear of the banner)

POSES = ["pose_sillon", "pose_cuerda", "pose_baile", "pose_celebracion"]
PROPS = ["pelota", "boombox", "zapatilla", "cronometro", "confeti", "cintillo"]
TEXTS = [  # (from frame, text in the banner)
    (0, "¿Mucho tiempo sentado\nmirando pantallas?"),
    (90, "¡Ponte de pie,\nestírate y salta!"),
    (240, "¡A mover\nla cola!"),
    (300, "¡Juega, muévete y\ndescansa la vista!"),
]
JUMP_EVERY = 15
DANCE_AT = 165  # the rope gives way to dancing


def hop(frame, start):
    """A jump every JUMP_EVERY frames: 0 on the floor, 1 at the top."""
    return math.sin(math.pi * ((frame - start) % JUMP_EVERY) / JUMP_EVERY)


def render(frame, S, bg, banner):
    t = frame / FPS
    canvas = background(bg, frame, FRAMES)

    # ---- scene 1: too long in front of a screen (0-3 s)
    if frame < 96:
        p = 1 - (1 - clamp(progress(frame, 0, 30))) ** 3
        shrink = 1 - clamp(progress(frame, 90, 6))
        put(canvas, S["pose_sillon"], -450 + (680 + 450) * p, Y + 10, scale=shrink, angle=math.sin(t * 2) * 3)
        alert = 1 + 0.1 * max(0.0, math.sin(t * 8))
        put(canvas, S["cronometro"], 1680, 200, scale=ease_out_back(progress(frame, 16, 14)) * alert * shrink,
            angle=math.sin(t * 16) * 3 if frame > 40 else 0)

    # ---- scene 2: jump and dance (3-8 s)
    if 90 <= frame < 246:
        out = 1 - clamp(progress(frame, 240, 6))
        if frame < DANCE_AT + 3:
            pop = ease_out_back(progress(frame, 96, 10))
            gone = 1 - clamp(progress(frame, DANCE_AT, 3))
            put(canvas, S["pose_cuerda"], 820, Y - hop(frame, 100) * 70 * (frame >= 100), scale=pop * gone)
        if frame >= DANCE_AT:
            sway = math.sin((frame - DANCE_AT) / 9) * 8
            put(canvas, S["pose_baile"], 820, Y - abs(math.sin((frame - DANCE_AT) / 9)) * 20,
                scale=ease_out_back(progress(frame, DANCE_AT, 8)) * out, angle=sway)
        beat = 1 + 0.08 * max(0.0, math.cos((frame - 100) / FPS * 2 * math.pi * 176 / 60 / 2))
        put(canvas, S["boombox"], 410, 560, scale=ease_out_back(progress(frame, 100, 14)) * beat * out)
        # the ball bounces on the right; the winged shoe slides across
        bounce = abs(math.sin((frame - 110) / 9)) * 170 if frame >= 110 else 0
        put(canvas, S["pelota"], 1330, 650 - bounce, scale=ease_out_back(progress(frame, 108, 12)) * out,
            angle=frame * 4)
        q = clamp(progress(frame, 130, 40))
        sx = 2200 - (2200 - 1300) * (1 - (1 - q) ** 3)
        put(canvas, S["zapatilla"], sx, 300 + math.sin(t * 5) * 14, scale=out * (frame >= 130))

    # ---- scene 3 and 4: full energy, then the logo (8-12 s)
    if frame >= 240:
        jump = math.sin(math.pi * clamp(progress(frame, 242, 18))) * 80
        q = progress(frame, 242, 24)  # 0.5 -> 1.25 -> 1.0
        pulse = 0.5 + 0.75 * ease_out_back(q * 2) if q < 0.5 else 1.25 - 0.25 * clamp((q - 0.5) * 2)
        out = 1 - clamp(progress(frame, 300, 8))
        put(canvas, S["confeti"], 820, 340 - jump, scale=pulse * out, angle=t * 15)
        # the T-Rex keeps celebrating and moves aside for the logo
        x = 820 - 100 * spring(progress(frame, 300, 20))
        put(canvas, S["pose_celebracion"], x, Y - jump, scale=ease_out_back(progress(frame, 240, 8)))
        if frame >= 300:
            put(canvas, S["logo"], 1340, 390, scale=spring(progress(frame, 306, 30)))

    banner.draw(canvas, frame)
    return fade_out(canvas, frame, FRAMES).convert("RGB")


def effects():
    """Boings on every jump, a fanfare at 8 s."""
    fx = np.zeros(int(musica.RATE * 12))
    musica.place(fx, musica.whoosh(0.6) * 0.6, 0.1)
    musica.place(fx, musica.whoosh(), 3.1)
    f = 100
    while f < DANCE_AT:
        musica.place(fx, musica.boing() * 0.9, f / FPS)
        f += JUMP_EVERY
    musica.place(fx, musica.whoosh(0.5), 130 / FPS)  # the winged shoe
    musica.place(fx, musica.fanfare(), 8.0)
    musica.place(fx, musica.whoosh(), 10.05)
    return fx


def assets():
    cut(HERE / "original" / "trex_actividad_poses.png", 2, 2, POSES, SPRITES)
    cut(HERE / "original" / "props_actividad.png", 2, 3, PROPS, SPRITES)
    S = {k: load(SPRITES, k, height=h) for k, h in (
        ("pose_sillon", 500), ("pose_cuerda", 540), ("pose_baile", 520), ("pose_celebracion", 540),
        ("pelota", 190), ("boombox", 260), ("zapatilla", 200), ("cronometro", 260), ("confeti", 640),
        ("logo", 500))}
    banner = Banner(load(SPRITES, "cintillo", width=820), TEXTS)
    bg = Image.open(HERE / "original" / "bg_juegos.jpg").convert("RGB")
    return lambda frame: render(frame, S, bg, banner)


if __name__ == "__main__":
    draw = assets()
    if len(sys.argv) > 1:
        preview(draw, [int(a) for a in sys.argv[1:]], HERE / "preview.png")
    else:
        # the fast tune, for a commercial about moving
        encode("mover_la_cola", "A mover la cola", FRAMES, draw, effects(), tune=3)

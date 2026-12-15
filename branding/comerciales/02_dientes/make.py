#!/usr/bin/env python3
"""Comercial 2 — "Dientes fuertes" (12 s, 1920x1080, 30 fps).

    python3 branding/comerciales/02_dientes/make.py            the video
    python3 branding/comerciales/02_dientes/make.py 60 170 ... a preview sheet

Writes system/media/comerciales/dientes_fuertes.mp4 and dientes_fuertes.fx.flac.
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

POSES = ["pose_dulce", "pose_cepillando", "pose_sonrisa", "pose_fuerte"]
PROPS = ["pasta_dental", "muela_feliz", "monstruo_azucar", "reloj_arena", "destellos", "cintillo"]
TEXTS = [  # (from frame, text in the banner)
    (0, "¿Comiste\nalgo dulce?"),
    (90, "¡Cepilla tus dientes\npor 2 minutos!"),
    (240, "¡Brillantes\ny sin caries!"),
    (300, "¡Dientes fuertes\ncomo un T-Rex!"),
]
BRUSH_FROM, BRUSH_TO = 100, 236  # the brushing, back and forth
STROKE = 7                       # frames per stroke


def render(frame, S, bg, banner):
    t = frame / FPS
    canvas = background(bg, frame, FRAMES)

    # ---- scene 1: something sweet (0-3 s)
    if frame < 96:
        p = ease_out_back(progress(frame, 0, 24))
        shrink = 1 - clamp(progress(frame, 90, 6))
        put(canvas, S["pose_dulce"], -400 + (680 + 400) * p, Y, scale=shrink)

    # the sugar monsters: jumping by the mouth until the brush sends them off (frame 180)
    if frame < 200:
        mx, my = (720, 360) if frame < 96 else (860, 330)
        come = ease_out_back(progress(frame, 16, 16))
        for i, (dx, dy, ph, side) in enumerate(((-230, -40, 0.0, -1), (230, -90, 1.9, 1))):
            hop = abs(math.sin(t * 4.2 + ph)) * 34
            x, y, s = mx + dx, my + dy - hop, come
            if frame >= 180:  # flung away, shrinking
                q = clamp(progress(frame, 180, 18))
                x += side * 520 * q ** 0.8
                y -= 260 * q - 300 * q * q
                s *= 1 - q
            put(canvas, S["monstruo_azucar"], x, y, scale=s, angle=math.sin(t * 6 + ph) * 12 + (frame >= 180) * side * 400 * clamp(progress(frame, 180, 18)))

    # ---- scene 2: brushing (3-8 s)
    if 90 <= frame < 246:
        pop = ease_out_back(progress(frame, 96, 10))
        out = 1 - clamp(progress(frame, 240, 6))
        scrub = math.sin((frame - BRUSH_FROM) / STROKE * math.pi) * 14 if BRUSH_FROM <= frame < BRUSH_TO else 0
        put(canvas, S["pose_cepillando"], 820 + scrub, Y, scale=pop * out, angle=scrub * 0.12)
        put(canvas, S["pasta_dental"], 400, 600, scale=ease_out_back(progress(frame, 102, 16)) * out,
            angle=math.sin(t * 2) * 4)
        # the 2-minute hourglass, turning gently
        put(canvas, S["reloj_arena"], 1680, 200, scale=ease_out_back(progress(frame, 110, 14)) * out,
            angle=math.sin(t * 1.6) * 10)

    # ---- scene 3: a bright smile (8-10 s)
    if 240 <= frame < 306:
        jump = math.sin(math.pi * clamp(progress(frame, 242, 18))) * 60
        pulse_t = progress(frame, 244, 20)
        pulse = 0.5 + 0.7 * ease_out_back(min(pulse_t * 1.6, 1)) if pulse_t < 0.6 else 1.2 - 0.2 * clamp((pulse_t - 0.6) / 0.4)
        out = 1 - clamp(progress(frame, 300, 6))
        put(canvas, S["destellos"], 820, 330 - jump, scale=pulse * out, angle=t * 20, alpha=0.95)
        put(canvas, S["pose_sonrisa"], 820, Y - jump, scale=ease_out_back(progress(frame, 240, 8)) * out)
        bounce = abs(math.sin(t * 5)) * 40
        put(canvas, S["muela_feliz"], 1260, 430 - bounce, scale=ease_out_back(progress(frame, 248, 12)) * out,
            angle=math.sin(t * 5) * 8)

    # ---- scene 4: strong teeth and the logo (10-12 s)
    if frame >= 300:
        put(canvas, S["pose_fuerte"], 720, Y, scale=ease_out_back(progress(frame, 300, 10)))
        put(canvas, S["logo"], 1340, 390, scale=spring(progress(frame, 306, 30)))

    banner.draw(canvas, frame)
    return fade_out(canvas, frame, FRAMES).convert("RGB")


def effects():
    """Boings for the monsters, the brush going shhk-shhk, a chime for the smile."""
    fx = np.zeros(int(musica.RATE * 12))
    musica.place(fx, musica.whoosh(), 0.05)
    for at in (0.7, 1.5, 2.3):
        musica.place(fx, musica.boing(), at)
    musica.place(fx, musica.whoosh(), 3.1)
    rnd = random.Random(4)
    f = BRUSH_FROM
    while f < BRUSH_TO:
        musica.place(fx, musica.brush(f) * rnd.uniform(0.8, 1.0), f / FPS)
        f += STROKE
    musica.place(fx, musica.whoosh(0.5), 6.0)   # monsters flung away
    musica.place(fx, musica.chime(), 8.0)       # shiny smile
    musica.place(fx, musica.whoosh(), 10.05)
    return fx


def assets():
    cut(HERE / "original" / "trex_dientes_poses.png", 2, 2, POSES, SPRITES)
    cut(HERE / "original" / "props_dientes.png", 2, 3, PROPS, SPRITES)
    S = {k: load(SPRITES, k, height=h) for k, h in (
        ("pose_dulce", 520), ("pose_cepillando", 520), ("pose_sonrisa", 520), ("pose_fuerte", 520),
        ("pasta_dental", 260), ("monstruo_azucar", 170), ("reloj_arena", 260), ("destellos", 640),
        ("muela_feliz", 240), ("logo", 500))}
    # this banner is taller than the first one's, with a zigzag over its right edge
    banner = Banner(load(SPRITES, "cintillo", width=700), TEXTS, y=872, trim=(0, 0, 60, 0))
    bg = Image.open(HERE / "original" / "bg_lavabo.jpg").convert("RGB")
    return lambda frame: render(frame, S, bg, banner)


if __name__ == "__main__":
    draw = assets()
    if len(sys.argv) > 1:
        preview(draw, [int(a) for a in sys.argv[1:]], HERE / "preview.png")
    else:
        encode("dientes_fuertes", "Dientes fuertes", FRAMES, draw, effects())

#!/usr/bin/env python3
"""Comercial 3 — "Combustible de dinosaurio" (12 s, 1920x1080, 30 fps).

    python3 branding/comerciales/03_comida/make.py            the video
    python3 branding/comerciales/03_comida/make.py 60 170 ... a preview sheet

Writes system/media/comerciales/combustible_dinosaurio.mp4 and combustible_dinosaurio.fx.flac.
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

POSES = ["pose_cansado", "pose_comiendo", "pose_energia", "pose_ok"]
PROPS = ["canasta_frutas", "bateria_llena", "vaso_agua", "dulces_tachados", "rayos_energia", "cintillo"]
TEXTS = [  # (from frame, text in the banner)
    (0, "¿Muchas golosinas\ny poca energía?"),
    (90, "¡Frutas, verduras\ny agua te dan poder!"),
    (240, "¡Combustible\nde dinosaurio!"),
    (300, "¡Come rico\ny crece fuerte!"),
]
BITES = (118, 150, 182, 214)  # frames where the T-Rex takes a bite


def render(frame, S, bg, banner):
    t = frame / FPS
    canvas = background(bg, frame, FRAMES)

    # ---- scene 1: no energy (0-3 s)
    if frame < 96:
        p = 1 - (1 - clamp(progress(frame, 0, 34))) ** 3  # slow, tired walk in
        shrink = 1 - clamp(progress(frame, 90, 6))
        nod = math.sin(t * 2.2) * 4
        put(canvas, S["pose_cansado"], -400 + (680 + 400) * p, Y - 10, scale=shrink, angle=nod)
        warn = 1 + 0.08 * max(0.0, math.sin(t * 7))  # warning pulse
        put(canvas, S["dulces_tachados"], 1220, 440, scale=ease_out_back(progress(frame, 20, 14)) * warn * shrink)

    # ---- scene 2: a healthy recharge (3-8 s)
    if 90 <= frame < 246:
        pop = ease_out_back(progress(frame, 96, 10))
        out = 1 - clamp(progress(frame, 240, 6))
        chew = max((math.exp(-(frame - b) / 5) for b in BITES if frame >= b), default=0)
        hop = abs(math.sin(t * 4)) * 14
        put(canvas, S["pose_comiendo"], 820, Y - hop, scale=pop * out * (1 + 0.03 * chew), angle=-3 * chew)
        put(canvas, S["canasta_frutas"], 430, 610, scale=ease_out_back(progress(frame, 104, 16)) * out)
        put(canvas, S["vaso_agua"], 1260, 600, scale=ease_out_back(progress(frame, 112, 16)) * out,
            angle=math.sin(t * 2.5) * 3)
        # the battery, blinking as it charges up
        blink = 1.0 if frame > 200 or (frame // 6) % 2 == 0 else 0.45
        put(canvas, S["bateria_llena"], 1650, 170, scale=ease_out_back(progress(frame, 124, 14)) * out, alpha=blink)

    # ---- scene 3: super dino mode (8-10 s)
    if 240 <= frame < 306:
        jump = math.sin(math.pi * clamp(progress(frame, 242, 18))) * 80
        q = progress(frame, 242, 24)  # 0.6 -> 1.25 -> 1.0
        pulse = 0.6 + 0.65 * ease_out_back(q * 2) if q < 0.5 else 1.25 - 0.25 * clamp((q - 0.5) * 2)
        out = 1 - clamp(progress(frame, 300, 6))
        put(canvas, S["rayos_energia"], 820, 360 - jump, scale=pulse * out, angle=math.sin(t * 9) * 4)
        put(canvas, S["pose_energia"], 820, Y - jump, scale=ease_out_back(progress(frame, 240, 8)) * out)

    # ---- scene 4: thumbs up and the logo (10-12 s)
    if frame >= 300:
        put(canvas, S["pose_ok"], 720, Y, scale=ease_out_back(progress(frame, 300, 10)))
        put(canvas, S["logo"], 1340, 390, scale=spring(progress(frame, 306, 30)))

    banner.draw(canvas, frame)
    return fade_out(canvas, frame, FRAMES).convert("RGB")


def effects():
    """A sleepy slide, crunchy bites, the power-up at 8 s."""
    fx = np.zeros(int(musica.RATE * 12))
    musica.place(fx, musica.whoosh(0.6) * 0.6, 0.1)
    musica.place(fx, musica.boing() * 0.8, 1.0)       # the crossed-out sweets
    musica.place(fx, musica.whoosh(), 3.1)
    for i, b in enumerate(BITES):
        musica.place(fx, musica.crunch(i), b / FPS)
    musica.place(fx, musica.powerup(), 8.0)
    musica.place(fx, musica.chime() * 0.6, 8.5)
    musica.place(fx, musica.whoosh(), 10.05)
    return fx


def assets():
    cut(HERE / "original" / "trex_comida_poses.png", 2, 2, POSES, SPRITES)
    cut(HERE / "original" / "props_comida.png", 2, 3, PROPS, SPRITES)
    S = {k: load(SPRITES, k, height=h) for k, h in (
        ("pose_cansado", 560), ("pose_comiendo", 520), ("pose_energia", 560), ("pose_ok", 520),
        ("canasta_frutas", 270), ("bateria_llena", 150), ("vaso_agua", 280), ("dulces_tachados", 290),
        ("rayos_energia", 620), ("logo", 500))}
    banner = Banner(load(SPRITES, "cintillo", width=820), TEXTS)
    bg = Image.open(HERE / "original" / "bg_cocina.jpg").convert("RGB")
    return lambda frame: render(frame, S, bg, banner)


if __name__ == "__main__":
    draw = assets()
    if len(sys.argv) > 1:
        preview(draw, [int(a) for a in sys.argv[1:]], HERE / "preview.png")
    else:
        # a different tune from the other commercials
        encode("combustible_dinosaurio", "Combustible de dinosaurio", FRAMES, draw, effects(), tune=2)

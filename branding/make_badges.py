#!/usr/bin/env python3
"""Cuts the 10 illustrated icons (branding/screens-original/iconos.png) into
panel/static/brand/iconos/<name>.png (transparent, 160 px), for the panel and the remote.

Run from the repository root:  python3 branding/make_badges.py
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "panel" / "static" / "brand" / "iconos"
NAMES = [["padres", "candado", "abierto", "sonido", "silencio"],
         ["despertador", "reloj-arena", "control", "encender", "ajustes"]]
SIZE = 160


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = np.asarray(Image.open(HERE / "screens-original" / "iconos.png").convert("RGB")).astype(float)
    # the sheet's gray: what differs clearly from it is an icon (or its dark glow)
    bg = np.median(np.concatenate([rgb[:40].reshape(-1, 3), rgb[-40:].reshape(-1, 3)]), axis=0)
    lum = rgb.mean(axis=2)
    dist = np.abs(rgb - bg).max(axis=2)
    # the icons' glow is a dark halo around them: keep only the colored part and its outline
    solid = (dist > 45) & ~((lum < bg.mean() - 10) & (dist < 75))
    solid = ndimage.binary_closing(solid, iterations=3)
    # fill specks inside the drawing, not the real holes (the lock's arch, the gear's middle)
    holes, _ = ndimage.label(ndimage.binary_fill_holes(solid) & ~solid)
    sizes = ndimage.sum(np.ones_like(lum), holes, range(holes.max() + 1))
    solid |= (sizes < 600)[holes] & (holes > 0)
    labels, n = ndimage.label(ndimage.binary_dilation(solid, iterations=14))
    boxes = [b for b in ndimage.find_objects(labels) if (b[0].stop - b[0].start) * (b[1].stop - b[1].start) > 150 ** 2]
    boxes.sort(key=lambda b: (round(b[0].start / 300), b[1].start))
    assert len(boxes) == 10, len(boxes)
    for i, box in enumerate(boxes):
        name = NAMES[i // 5][i % 5]
        crop = rgb[box]
        mask = ndimage.binary_dilation(solid[box], iterations=1)
        # soft edge, and the gray taken out of the edge pixels
        ramp = np.clip((dist[box] - 20) / 50, 0, 1)
        alpha = np.where(ndimage.binary_erosion(mask, iterations=2), 1.0, ramp * mask)
        alpha = ndimage.gaussian_filter(alpha, 0.6)
        a = np.maximum(alpha, 1e-3)[..., None]
        color = np.clip((crop - (1 - a) * bg) / a, 0, 255)
        im = Image.fromarray(np.dstack([color, alpha * 255]).astype(np.uint8), "RGBA")
        im = im.crop(im.getbbox())
        side = max(im.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        sq.resize((SIZE, SIZE), Image.LANCZOS).save(OUT / f"{name}.png", optimize=True)
        print(OUT / f"{name}.png")


if __name__ == "__main__":
    main()

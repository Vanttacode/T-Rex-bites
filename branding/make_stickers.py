#!/usr/bin/env python3
"""Cuts the sticker sheets (branding/stickers-original/*.jpg, 2 rows x 5) into
transparent PNGs: panel/static/stickers/<id>.png + stickers.json.

The panel offers them as ready-made channel logos.
Run from the repository root:  python3 branding/make_stickers.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "panel" / "static" / "stickers"

SHEETS = [
    ("aventura", "Aventura", ["cohete:Cohete", "estrella:Estrella", "varita:Varita mágica", "globo:Globo de diálogo",
                              "robot:Robot", "escudo-dino:Escudo dino", "heroe:Superhéroe", "arcoiris:Arcoíris",
                              "pelota:Pelota", "planeta:Planeta"]),
    ("ciencia", "Ciencia y escuela", ["mundo:Mundo", "microscopio:Microscopio", "quimica:Química", "idea:Idea",
                                      "libro:Libro", "abaco:Ábaco", "telescopio:Telescopio", "atomo:Átomo",
                                      "graduacion:Graduación", "pintura:Pintura"]),
    ("naturaleza", "Animales y naturaleza", ["dino:Dino", "leon:León", "ballena:Ballena", "isla:Isla",
                                             "mariposa:Mariposa", "buho:Búho", "hoja:Hoja", "montana:Montaña",
                                             "sol:Sol", "huella:Huella"]),
    ("musica", "Música y fiesta", ["radio:Radio", "audifonos:Audífonos", "notas:Notas", "guitarra:Guitarra",
                                   "microfono:Micrófono", "disco:Disco", "estrella-baile:Estrella bailando",
                                   "fiesta:Fiesta", "tambor:Tambor", "teclado:Teclado"]),
    ("juegos", "Juegos y deportes", ["videojuegos:Videojuegos", "trofeo:Trofeo", "futbol:Fútbol",
                                     "basquetbol:Básquetbol", "carreras:Carreras", "arcade:Arcade", "rayo:Rayo",
                                     "skate:Skate", "cronometro:Cronómetro", "medalla:Medalla"]),
]
SIZE = 256


def cut_out(rgb, tol_lo=9, tol_hi=34):
    """Transparent background: the cream that touches the border of the sheet."""
    bg = np.median(np.concatenate([rgb[:20].reshape(-1, 3), rgb[-20:].reshape(-1, 3)]), axis=0)
    dist = np.abs(rgb.astype(int) - bg).max(axis=2)
    near = dist < tol_hi
    labels, _ = ndimage.label(near)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    outside = np.isin(labels, edge[edge > 0])
    alpha = np.where(outside, np.clip((dist - tol_lo) / (tol_hi - tol_lo), 0, 1), 1.0)
    a = alpha[..., None]
    color = np.where(a > 0, (rgb - (1 - a) * bg) / np.maximum(a, 1e-3), 0)
    return np.dstack([np.clip(color, 0, 255), alpha * 255]).astype(np.uint8)


def spans(profile, min_gap):
    """Runs of non-empty rows/columns, merging gaps smaller than min_gap."""
    on = np.flatnonzero(profile > 0)
    runs, start, last = [], on[0], on[0]
    for i in on[1:]:
        if i - last > min_gap:
            runs.append((start, last + 1))
            start = i
        last = i
    runs.append((start, last + 1))
    return runs


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for sheet, group, items in SHEETS:
        rgba = cut_out(np.asarray(Image.open(HERE / "stickers-original" / f"{sheet}.jpg").convert("RGB")).astype(float))
        mask = rgba[..., 3] > 40
        rows = spans(mask.sum(axis=1), 60)
        rows = sorted(rows, key=lambda r: r[1] - r[0], reverse=True)[:2]
        rows.sort()
        assert len(rows) == 2, (sheet, rows)
        n = 0
        for top, bottom in rows:
            band = mask[top:bottom]
            cols = band.any(axis=0)
            left, right = np.flatnonzero(cols)[[0, -1]]
            width = (right - left) / 5
            for k in range(5):
                x0, x1 = int(left + k * width), int(left + (k + 1) * width) + 1
                cell = Image.fromarray(rgba[top:bottom, x0:x1])
                cell = cell.crop(cell.getbbox())
                side = max(cell.size) + 16
                tile = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                tile.alpha_composite(cell, ((side - cell.width) // 2, (side - cell.height) // 2))
                tile = tile.resize((SIZE, SIZE), Image.LANCZOS)
                sid, label = items[n].split(":")
                tile.save(OUT / f"{sid}.png", optimize=True)
                manifest.append({"id": sid, "label": label, "group": group})
                n += 1
    (OUT / "stickers.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    print(len(manifest), "stickers")


if __name__ == "__main__":
    main()

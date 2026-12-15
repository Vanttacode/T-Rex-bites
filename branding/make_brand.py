#!/usr/bin/env python3
"""Builds every T-Rex Bites logo file from the original art in this folder.

Run from the repository root:  python3 branding/make_brand.py
It writes the transparent logos and app icons to panel/static/brand/ and
the corner logo the channels show by default (panel/static/logo-trexbites.png).
The TV screens are made by branding/make_screens.py.
"""
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "panel" / "static" / "brand"


def remove_background(im, bg, tol_lo, tol_hi, holes_min=0, holes_top=0):
    """Makes the flat background around the logo transparent.

    The background is everything of the background color that touches the
    border (the navy outline stops it). Enclosed spots of the same color
    bigger than holes_min below the line holes_top (the inside of letters
    like B and R) are background too.
    """
    im = im.convert("RGB")
    w, h = im.size
    px = im.load()

    def dist(c):
        return max(abs(c[0] - bg[0]), abs(c[1] - bg[1]), abs(c[2] - bg[2]))

    d = [[0] * w for _ in range(h)]
    for y in range(h):
        row = d[y]
        for x in range(w):
            row[x] = dist(px[x, y])

    seen = bytearray(w * h)
    region = bytearray(w * h)

    def flood(seeds, limit):
        q = deque(seeds)
        out = []
        for x, y in seeds:
            seen[y * w + x] = 1
        while q:
            x, y = q.popleft()
            out.append((x, y))
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    i = ny * w + nx
                    if not seen[i] and d[ny][nx] < limit:
                        seen[i] = 1
                        q.append((nx, ny))
        return out

    border = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + \
             [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    border = [(x, y) for x, y in border if d[y][x] < tol_hi]
    for x, y in flood(border, tol_hi):
        region[y * w + x] = 1

    if holes_min:
        for y in range(holes_top, h):
            for x in range(w):
                i = y * w + x
                if not seen[i] and d[y][x] < tol_lo + 4:
                    spot = flood([(x, y)], tol_hi)
                    if len(spot) >= holes_min:
                        for sx, sy in spot:
                            region[sy * w + sx] = 1

    out = Image.new("RGBA", (w, h))
    op = out.load()
    span = float(tol_hi - tol_lo)
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if not region[y * w + x]:
                op[x, y] = (r, g, b, 255)
                continue
            a = (d[y][x] - tol_lo) / span
            if a <= 0:
                op[x, y] = (0, 0, 0, 0)
                continue
            a = min(1.0, a)
            # take the background color back out of the soft edge
            c = [int(max(0, min(255, (v - (1 - a) * k) / a))) for v, k in zip((r, g, b), bg)]
            op[x, y] = (c[0], c[1], c[2], int(a * 255))
    return out.crop(out.getbbox())


def fit(im, size):
    im = im.copy()
    im.thumbnail((size, size), Image.LANCZOS)
    return im


def on_square(mark, size, pad, bg, radius):
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if bg:
        ImageDraw.Draw(tile).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=bg)
    m = fit(mark, size - 2 * pad)
    tile.alpha_composite(m, ((size - m.width) // 2, (size - m.height) // 2))
    return tile


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cream = (252, 246, 227)

    vertical = remove_background(Image.open(HERE / "logo-original-crema.jpg"), cream, 10, 48,
                                 holes_min=900, holes_top=1250)
    fit(vertical, 1024).save(OUT / "logo-vertical.png", optimize=True)
    fit(vertical, 420).save(OUT / "logo-vertical-sm.png", optimize=True)

    # the TV alone: the part above the gap between the TV and the name
    alpha = vertical.getchannel("A")
    w, h = vertical.size
    rows = [sum(1 for x in range(0, w, 4) if alpha.getpixel((x, y)) > 40) for y in range(h)]
    cut = next(y for y in range(int(h * 0.45), h) if rows[y] == 0)
    tv = vertical.crop((0, 0, w, cut))
    tv = tv.crop(tv.getbbox())
    fit(tv, 512).save(OUT / "tv.png", optimize=True)
    fit(tv, 128).save(OUT / "tv-128.png", optimize=True)
    fit(tv, 64).save(OUT / "favicon-64.png", optimize=True)

    # the TV with the name on its screen: the corner logo channels show by default
    badge = remove_background(Image.open(HERE / "logo-original-tele.png"), (142, 137, 131), 34, 80)
    fit(badge, 512).save(OUT / "logo-tele.png", optimize=True)
    fit(badge, 256).save(HERE.parent / "panel" / "static" / "logo-trexbites.png", optimize=True)

    # app icons (home screen of phones): the TV on a cream tile
    for size in (192, 512):
        on_square(tv, size, int(size * 0.1), (253, 246, 228, 255), int(size * 0.22)).save(
            HERE.parent / "panel" / "static" / f"icon-{size}.png", optimize=True)
    on_square(tv, 512, 96, (253, 246, 228, 255), 0).save(OUT / "icon-maskable-512.png", optimize=True)
    print("ok", vertical.size, tv.size, badge.size)


if __name__ == "__main__":
    main()

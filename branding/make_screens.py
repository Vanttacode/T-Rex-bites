#!/usr/bin/env python3
"""Draws the T-Rex Bites TV screens (1920x1080 PNG) into system/media/.

Run from the repository root after make_brand.py:  python3 branding/make_screens.py
The installer copies the PNGs to /opt/trexbites/media and turns bienvenida,
ident and fin_transmision into short videos with ffmpeg.
"""
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "panel" / "static" / "brand"
FONTS = ROOT / "panel" / "static" / "fonts"
OUT = ROOT / "system" / "media"
ART = Path(__file__).resolve().parent / "screens-original"
W, H = 1920, 1080

NAVY = (30, 51, 84)
NAVY_DEEP = (19, 33, 57)
CREAM = (255, 248, 232)
SOFT = (196, 209, 229)
TEAL = (18, 162, 139)
TEAL_LIGHT = (63, 208, 181)
YELLOW = (247, 199, 74)
PINK = (232, 69, 107)
GREEN = (93, 181, 77)
BLUE = (108, 152, 222)


def font(name, size):
    files = {"title": "fredoka-latin-700-normal.woff2", "display": "fredoka-latin-600-normal.woff2",
             "body": "nunito-latin-700-normal.woff2", "bold": "nunito-latin-800-normal.woff2"}
    return ImageFont.truetype(str(FONTS / files[name]), size)


def background(stars=False):
    """Navy with a soft light in the middle, faint TV lines and the brand stripe below."""
    im = Image.new("RGB", (W, H), NAVY_DEEP)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((W * 0.05, -H * 0.35, W * 0.95, H * 1.05), fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    im = Image.composite(Image.new("RGB", (W, H), (46, 72, 114)), im, glow)
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, H, 4):
        d.line((0, y, W, y), fill=(0, 0, 0, 16))
    if stars:
        rnd = random.Random(42)
        for _ in range(140):
            x, y, r = rnd.randrange(W), rnd.randrange(int(H * 0.8)), rnd.choice((1.5, 2, 2.5, 3.5))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 248, 232, rnd.randrange(90, 230)))
    # the stripe: the logo's letters, left to right
    colors = [TEAL, TEAL, YELLOW, PINK, TEAL, PINK, TEAL, YELLOW, PINK]
    band = W / len(colors)
    for i, c in enumerate(colors):
        d.rectangle((round(i * band), H - 16, round((i + 1) * band), H), fill=c)
    return im


def logo(name, height):
    im = Image.open(BRAND / name).convert("RGBA")
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def paste_logo(im, lg, x, y, shadow=True):
    if shadow:
        sh = Image.new("RGBA", lg.size, (0, 0, 0, 0))
        sh.putalpha(lg.getchannel("A").point(lambda a: a * 0.3))
        sh = sh.filter(ImageFilter.GaussianBlur(30))
        im.paste((0, 0, 0), (x, y + 30), sh)
    im.paste(lg, (x, y), lg)


def text(d, xy, s, f, fill, anchor="mm", stroke=0):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=NAVY_DEEP)


def centered_screen(title, subtitle, logo_name="tv.png", logo_h=470, title_color=YELLOW, stars=False, extra=None):
    im = background(stars)
    lg = logo(logo_name, logo_h)
    top = 110 if extra is None else 80
    paste_logo(im, lg, (W - lg.width) // 2, top)
    d = ImageDraw.Draw(im)
    y = top + logo_h + 120
    text(d, (W // 2, y), title, font("title", 128), title_color, stroke=8)
    text(d, (W // 2, y + 120), subtitle, font("body", 54), SOFT)
    if extra:
        extra(d, y + 205)
    return im


def pill(d, cx, cy, s, f, fg, bg):
    l, t, r, b = d.textbbox((cx, cy), s, font=f, anchor="mm")
    d.rounded_rectangle((l - 40, t - 24, r + 40, b + 24), radius=(b - t + 48) // 2, fill=bg)
    d.text((cx, cy), s, font=f, fill=fg, anchor="mm")


def welcome():
    im = background()
    lg = logo("logo-vertical.png", 820)
    paste_logo(im, lg, 170, (H - 820) // 2 - 10, shadow=False)
    d = ImageDraw.Draw(im)
    x = 830
    d.text((x, 250), "¡Bienvenidos!", font=font("title", 120), fill=YELLOW, anchor="lm", stroke_width=8, stroke_fill=NAVY_DEEP)
    d.text((x, 400), "Tu canal de tele en casa está listo.", font=font("body", 52), fill=CREAM, anchor="lm")
    d.text((x, 470), "Sube tus videos desde el computador:", font=font("body", 52), fill=SOFT, anchor="lm")
    f = font("display", 76)
    l, t, r, b = d.textbbox((x, 600), "http://trexbites.local", font=f, anchor="lm")
    d.rounded_rectangle((l - 36, t - 26, r + 36, b + 26), radius=40, fill=TEAL)
    d.text((x, 600), "http://trexbites.local", font=f, fill=(255, 255, 255), anchor="lm")
    d.text((x, 760), "Control remoto en el teléfono:", font=font("body", 46), fill=SOFT, anchor="lm")
    d.text((x, 830), "http://control.local", font=font("display", 60), fill=TEAL_LIGHT, anchor="lm")
    return im


def wifi():
    im = background()
    lg = logo("logo-vertical.png", 760)
    paste_logo(im, lg, 120, (H - 760) // 2 - 10, shadow=False)
    d = ImageDraw.Draw(im)
    x = 720
    d.text((x, 130), "Configura el WiFi", font=font("title", 104), fill=YELLOW, anchor="lm", stroke_width=8, stroke_fill=NAVY_DEEP)
    steps = [
        ("En tu teléfono, conéctate a la red WiFi:", "T-Rex Bites Config", None),
        ("Se abre sola la página de configuración", None, "Si no se abre, entra a http://10.42.0.1"),
        ("PIN 1234, elige tu WiFi y escribe la clave", None, None),
    ]
    y = 300
    for i, (line, big, small) in enumerate(steps, 1):
        d.ellipse((x, y - 38, x + 76, y + 38), fill=TEAL)
        d.text((x + 38, y), str(i), font=font("title", 52), fill=(255, 255, 255), anchor="mm")
        d.text((x + 110, y), line, font=font("body", 48), fill=CREAM, anchor="lm")
        y += 82
        if big:
            pill(d, x + 110 + d.textlength(big, font=font("display", 70)) / 2, y + 22, big, font("display", 70), NAVY, YELLOW)
            y += 140
        if small:
            d.text((x + 110, y - 18), small, font=font("body", 38), fill=SOFT, anchor="lm")
            y += 70
        y += 40
    d.text((x, 960), "Después la tele empieza sola.", font=font("body", 42), fill=SOFT, anchor="lm")
    return im


def art(name):
    """One of the illustrated screens in branding/screens-original, at TV size."""
    return Image.open(ART / name).convert("RGB").resize((W, H), Image.LANCZOS)


def next_frame():
    """"A continuación" with the TV's screen cut out: the next program plays
    behind it. Also returns where the screen is, for ffmpeg."""
    im = art("a_continuacion.jpg")
    a = np.asarray(im).astype(int)
    light = a.mean(axis=2) >= 90
    labels, _ = ndimage.label(light)
    screen = labels == labels[700, 1335]
    ys, xs = np.nonzero(screen)
    hull = ConvexHull(np.column_stack((xs, ys)))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([(int(xs[i]), int(ys[i])) for i in hull.vertices], fill=255)
    # a little smaller than the glass, so the bezel's outline stays on top
    mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    frame = im.convert("RGBA")
    frame.putalpha(Image.eval(mask, lambda v: 255 - v))
    x0, y0, x1, y1 = mask.getbbox()
    box = {"x": x0, "y": y0, "w": (x1 - x0) // 2 * 2, "h": (y1 - y0) // 2 * 2,
           # the program's name, on a label under the title
           "label_x": 1430, "label_y": 1008}
    return frame, box


def guide_picture():
    """The dinosaur on TV from the guide artwork, for the guide's picture box."""
    im = Image.open(ART / "guia_base_2.jpg").convert("RGB")
    w, h = im.size
    crop = im.crop((int(w * 0.545), int(h * 0.02), int(w * 0.965), int(h * 0.64)))
    crop.thumbnail((900, 900), Image.LANCZOS)
    return crop


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    frame, box = next_frame()
    screens = {
        "a_dormir.png": centered_screen("¡A dormir!", "T-Rex Bites vuelve mañana", stars=True),
        "se_acabo.png": centered_screen("¡Se acabó la tele por hoy!", "Mañana hay más T-Rex Bites", title_color=YELLOW),
        "configurar_wifi.png": wifi(),
        "bienvenida.png": welcome(),
        # the illustrated screens
        "ident.png": art("carta_de_ajuste.jpg"),
        "ya_volvemos.png": art("ya_volvemos.jpg"),
        "a_continuacion.png": art("a_continuacion.jpg"),
        "a_continuacion_marco.png": frame,
        "fin_transmision.png": art("fin_transmisiones.jpg"),
        "guia.png": guide_picture(),
    }
    (OUT / "a_continuacion.json").write_text(json.dumps(box) + "\n")
    for name, im in screens.items():
        im.save(OUT / name, optimize=True)
        print(OUT / name)


if __name__ == "__main__":
    main()

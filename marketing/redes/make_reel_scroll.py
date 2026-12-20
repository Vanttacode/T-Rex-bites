"""Hook reel: what scrolling does to a child's brain -> back to the TV of before.
Same story as the carousel (make_carrusel_scroll.py), built to stop the thumb
in the first second.

    python3 marketing/redes/make_reel_scroll.py  ->  salida/reels/reel_6_scroll_cerebro.mp4
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_reels as R  # noqa: E402
from kit import (CITY, CORAL, CREAM, NAVY, PRICES, TEAL, WHITE, YELLOW, canvas, color_bars, contact,  # noqa: E402
                 draw_text, font, logo, pill, rounded, shadowed, sprite)
from make_carrusel_scroll import DARK, SITE, loop, phone  # noqa: E402
from make_contenido import DIBUJOS, cartoon  # noqa: E402
from make_redes import checklist  # noqa: E402

W, H = R.W, R.H


def dark():
    c = canvas(W, H, NAVY)
    d = ImageDraw.Draw(c)
    for y in range(0, H, 6):
        d.line((0, y, W, y), fill=(28, 38, 70, 255), width=2)
    color_bars(c, (0, 0, W, 16))
    color_bars(c, (0, H - 16, W, H))
    return c


DARK_BG = None


def bg_dark():
    global DARK_BG
    if DARK_BG is None:
        DARK_BG = dark()
    return DARK_BG.copy()


def light(f, right):
    c = canvas(W, H)
    R.vhs(c, f, "PLAY", right)
    return c


def main():
    # 1 — the hook: a phone scrolling like crazy, the question already on screen at frame 0
    t1 = R.title_layer([("¿Qué le hace esto", CREAM), ("al cerebro", YELLOW), ("de tu hijo?", CORAL)], 108, max_w=960)
    stop = R.pill_layer("¡No sigas deslizando!", 54, CORAL)

    def s1(f):
        c = bg_dark()
        ph = phone(900, offset=sum(0.12 + k * 0.012 for k in range(f)))
        shake = (np.sin(f * 1.7) * 6, np.cos(f * 2.3) * 6) if f > 40 else (0, 0)
        R.paste(c, ph, W // 2 + shake[0], 1230 + shake[1], "mm")
        R.pop(c, t1, W // 2, 380, R.prog(f, 0, 5))
        if f > 55:
            R.pop(c, stop, W // 2, 1780, R.prog(f, 56, 8))
        return c

    # 2 — what scrolling is
    t2 = R.title_layer([("Esto es", CREAM), ("el scroll", YELLOW)], 120)
    lines = [R.text_layer(t, 56, kind="body7", width=470, color=CREAM) for t in
             ("Un video. Otro. Otro más…", "No tiene final.", "Lo elige un algoritmo, no tú.")]

    def s2(f):
        c = bg_dark()
        R.paste(c, phone(700, offset=f * 0.08), 300, 1150, "mm")
        R.pop(c, t2, W // 2, 330, R.prog(f, 0, 12))
        for i, ln in enumerate(lines):
            R.slide(c, ln, 790, 880 + i * 240, R.prog(f, 14 + i * 16, 12), dx=200, dy=0)
        return c

    # 3 — the reward loop
    t3 = R.title_layer(["Un premio", ("cada pocos segundos", CORAL)], 96)
    ring = R.layer(lambda im: (loop(im, W // 2, 450, 330, [("Desliza", TEAL), ("Video nuevo", YELLOW),
                                                            ("¡Premio!", CORAL), ("Quiere otro", NAVY)]),
                               draw_text(im, (W // 2, 450), "dopamina", font("title", 50), fill=CORAL)), h=900)
    t3b = R.text_layer("Y su cerebro todavía se está formando.", 54, kind="body7")

    def s3(f):
        c = light(f, "CH 03")
        R.pop(c, t3, W // 2, 400, R.prog(f, 0, 12))
        ang = min(f, 40) * 0.0 + np.sin(f / 10) * 3
        r = ring.rotate(ang, resample=Image.BICUBIC, center=(ring.width / 2, ring.height / 2))
        R.pop(c, r, W // 2, 1000, R.prog(f, 8, 16))
        R.slide(c, t3b, W // 2, 1560, R.prog(f, 40, 12), dy=60)
        return c

    # 4 — what parents see at home
    t4 = R.title_layer([("¿Te suena?", CORAL)], 130)
    items = ["Le cuesta concentrarse", "Todo le aburre", "Pataletas sin pantalla", "Duerme peor"]
    rows = [R.layer(lambda im, t=t: checklist(im, 60, 20, [t], 60, gap=1.6, max_w=900), h=160) for t in items]
    rex = shadowed(sprite("trex_durmiendo", height=340), (8, 10))

    def s4(f):
        c = light(f, "CH 03")
        R.pop(c, t4, W // 2, 380, R.prog(f, 0, 10))
        for i, row in enumerate(rows):
            R.slide(c, row, 90 + row.width // 2, 700 + i * 170, R.prog(f, 8 + i * 9, 10), dx=-500, dy=0)
        R.pop(c, rex, W // 2, 1500, R.prog(f, 46, 12))
        return c

    # 5 — the experts
    t5 = R.title_layer(["La OMS", ("recomienda", TEAL)], 120)

    def card(im):
        rounded(im, (60, 20, W - 60, 620), 40, fill=WHITE, outline=NAVY, width=7, shadow=(0, 14))
        draw_text(im, (W // 2, 120), "Menores de 2 años", font("body7", 54), fill=NAVY)
        draw_text(im, (W // 2, 210), "nada de pantallas", font("title", 72), fill=CORAL)
        draw_text(im, (W // 2, 360), "De 2 a 4 años", font("body7", 54), fill=NAVY)
        draw_text(im, (W // 2, 450), "máximo 1 hora al día", font("title", 72), fill=CORAL)
        draw_text(im, (W // 2, 560), "y mientras menos, mejor", font("body", 40), fill=(80, 90, 115))
    card_l = R.layer(card, h=700)
    t5b = R.text_layer("El problema no es la tele: es lo que no termina nunca.", 56, kind="body7", color=CORAL)

    def s5(f):
        c = light(f, "CH 03")
        R.pop(c, t5, W // 2, 400, R.prog(f, 0, 12))
        R.slide(c, card_l, W // 2, 960, R.prog(f, 10, 14), dy=400)
        R.slide(c, t5b, W // 2, 1500, R.prog(f, 44, 12), dy=60)
        return c

    # 6 — back to the TV of before
    tv = R.TV(780)
    clip = tv.clip(DIBUJOS / "jack_and_the_beanstalk_1933_b.mp4", 6, 130)
    still = tv.render(tv.still(cartoon("jack_and_the_beanstalk_1933_b", 6)))
    t6 = R.title_layer(["Vuelve a", ("la tele de antes", TEAL)], 110)
    p6 = [R.pill_layer(t, 50, col) for t, col in
          (("Canales con horario", TEAL), ("Hora de dormir", CORAL), ("Sin scroll", YELLOW))]

    def s6(f):
        c = light(f, "CH 03")
        R.pop(c, t6, W // 2, 380, R.prog(f, 0, 12))
        scr = tv.render(clip[min(f, len(clip) - 1)]) if clip else still
        R.slide(c, scr, W // 2, 1010, R.prog(f, 6, 14), dy=500)
        for i, p in enumerate(p6):
            R.pop(c, p, W // 2, 1490 + i * 115, R.prog(f, 34 + i * 10, 10))
        return c

    # 7 — call to action
    lg = logo(420)
    t7 = R.title_layer([("Menos scroll,", CREAM), ("más infancia", YELLOW)], 120)
    site = R.pill_layer(SITE, 66, CORAL)
    price = R.text_layer(f"Instalada en tu casa en {CITY} · desde {PRICES['instalacion']}", 44, kind="body7",
                         color=CREAM)
    wa = R.layer(lambda im: contact(im, W // 2, 60, 50, CREAM), h=140)

    def s7(f):
        c = bg_dark()
        R.pop(c, lg, W // 2, 470, R.prog(f, 0, 16))
        R.pop(c, t7, W // 2, 960, R.prog(f, 10, 14))
        R.pop(c, site, W // 2, 1260, R.prog(f, 22, 14))
        R.slide(c, price, W // 2, 1400, R.prog(f, 30, 12), dy=40)
        R.slide(c, wa, W // 2, 1540, R.prog(f, 36, 12), dy=40)
        return c

    R.encode("reel_6_scroll_cerebro", [(84, s1), (96, s2), (100, s3), (96, s4), (104, s5), (110, s6), (130, s7)],
             music_start=10)


if __name__ == "__main__":
    main()

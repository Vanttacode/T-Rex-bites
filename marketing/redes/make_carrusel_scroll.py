"""Instagram carousel: what scrolling does to a child's brain, and the way back
to the TV of before with T-Rex Bites. 8 slides, 1080x1350.

    python3 marketing/redes/make_carrusel_scroll.py  ->  salida/carrusel_scroll/
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (CITY, CORAL, CREAM, NAVY, PRICES, TEAL, WHITE, YELLOW, canvas, color_bars, contact,  # noqa: E402
                 draw_text, font, logo, paragraph, paste, pill, puffy, rounded, save, shadowed, sprite,
                 tv_with, wrap)
from make_contenido import cartoon, on_screen, two_columns  # noqa: E402
from make_redes import checklist, dots, vhs  # noqa: E402

N = 8
OUT = "carrusel_scroll/"
W, H = 1080, 1350
SITE = "trexbites.vercel.app"
DARK = (6, 10, 26)


def phone(h, glitch=False, offset=0.0):
    """A phone showing an endless feed."""
    w = round(h * 0.52)
    im = Image.new("RGBA", (w + 24, h + 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((18, 22, w + 18, h + 22), w // 7, fill=DARK)
    d.rounded_rectangle((0, 0, w, h), w // 7, fill=(25, 28, 40), outline=CREAM, width=6)
    m = round(w * 0.07)
    sx0, sy0, sx1, sy1 = m, m * 2, w - m, h - m * 2
    d.rounded_rectangle((sx0, sy0, sx1, sy1), w // 12, fill=(14, 16, 26))
    colors = [CORAL, TEAL, YELLOW, (120, 90, 200), (60, 160, 230)]
    card_h = round((sy1 - sy0) * 0.42)
    y = sy0 - card_h * 0.35 - (offset % 1) * card_h
    i = int(offset)
    while y < sy1:
        top, bot = max(sy0 + 4, y), min(sy1 - 4, y + card_h - 14)
        if bot > top:
            d.rounded_rectangle((sx0 + 12, top, sx1 - 12, bot), 22, fill=colors[i % len(colors)])
            # a play triangle and two "like" dots on each card
            cy = (top + bot) / 2
            if bot - top > 80:
                cx = (sx0 + sx1) / 2
                r = card_h * 0.12
                d.polygon([(cx - r * 0.7, cy - r), (cx - r * 0.7, cy + r), (cx + r, cy)], fill=CREAM)
        y += card_h
        i += 1
    d.rounded_rectangle((w // 2 - w // 7, m * 0.7, w // 2 + w // 7, m * 1.3), 8, fill=DARK)
    # the swipe arrow
    ax = sx1 - 40
    for k in range(3):
        yy = sy0 + (sy1 - sy0) * (0.30 + k * 0.17)
        d.line([(ax - 26, yy + 22), (ax, yy), (ax + 26, yy + 22)], fill=CREAM, width=9)
    return im


def slide_cover():
    c = canvas(W, H, NAVY)
    d = ImageDraw.Draw(c)
    for y in range(0, H, 6):
        d.line((0, y, W, y), fill=(28, 38, 70, 255), width=2)
    color_bars(c, (0, 0, W, 16))
    y = puffy(c, W // 2, 70, [("¿Qué le hace", CREAM), ("el scroll al cerebro", YELLOW), ("de tu hijo?", CORAL)],
              96, max_w=1000)
    ph = shadowed(phone(700), (0, 0))
    paste(c, ph.rotate(-8, resample=Image.BICUBIC, expand=True), W // 2 - 40, y + 30, "mt")
    rex = sprite("trex_guinando", height=300)
    paste(c, rex, W - 170, H - 150, "mb")
    pill(c, 300, H - 120, "Desliza  »", 46, fill=YELLOW, color=NAVY)
    dots_dark(c, H - 40, 0)
    save(c, OUT + "01_portada.png")


def dots_dark(c, y, current):
    d = ImageDraw.Draw(c)
    cx = W // 2 - (N - 1) * 17
    for i in range(N):
        r = 9 if i == current else 6
        d.ellipse((cx + i * 34 - r, y - r, cx + i * 34 + r, y + r), fill=CREAM if i == current else (90, 100, 130))


def base(i, title, left="PLAY", size=80):
    c = canvas(W, H)
    vhs(c, left, f"{i + 1}/{N}")
    y = puffy(c, W // 2, 110, title, size, max_w=1000)
    return c, y


def done(c, i, name):
    dots(c, H - 40, N, i)
    save(c, OUT + name)


def slide_que_es():
    c, y = base(1, ["¿Qué es", ("el scroll?", CORAL)])
    paste(c, phone(660), 260, y + 40, "mt")
    x, yy = 530, y + 80
    for head, txt in (("Deslizar el dedo", "Un video, otro, otro… sin parar."),
                      ("No tiene final", "Siempre hay uno más. Nunca termina."),
                      ("Lo elige una app", "No lo eliges tú: lo elige un algoritmo.")):
        draw_text(c, (x, yy), head, font("title", 48), fill=TEAL, anchor="lt")
        yy = paragraph(c, x, yy + 64, txt, 40, 500, kind="body", align="left") + 44
    paragraph(c, W // 2, H - 250, "Está diseñado para que sea muy difícil dejarlo. Para un adulto ya cuesta… "
              "imagínate para un niño.", 40, 940, kind="body7")
    done(c, 1, "02_que_es_el_scroll.png")


def loop(c, cx, cy, r, steps):
    """Steps arranged in a circle with arrows between them."""
    d = ImageDraw.Draw(c)
    n = len(steps)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=NAVY, width=8)
    for k in range(n):  # arrow heads between steps
        a = math.radians(-90 + (k + 0.5) * 360 / n)
        ax, ay = cx + r * math.cos(a), cy + r * math.sin(a)
        t = a + math.pi / 2
        s = 26
        d.polygon([(ax + s * math.cos(t), ay + s * math.sin(t)),
                   (ax - s * 0.8 * math.cos(t - 1.2), ay - s * 0.8 * math.sin(t - 1.2)),
                   (ax - s * 0.8 * math.cos(t + 1.2), ay - s * 0.8 * math.sin(t + 1.2))], fill=NAVY)
    for k, (txt, col) in enumerate(steps):
        a = math.radians(-90 + k * 360 / n)
        pill(c, round(cx + r * math.cos(a)), round(cy + r * math.sin(a)), txt, 40, fill=col,
             color=NAVY if col == YELLOW else CREAM, pad=(30, 18))


def slide_premio():
    c, y = base(2, ["Un premio", ("cada pocos segundos", CORAL)], size=76)
    loop(c, W // 2, y + 330, 300, [("Desliza", TEAL), ("Video nuevo", YELLOW), ("¡Premio!", CORAL),
                                   ("Quiere otro", NAVY)])
    draw_text(c, (W // 2, y + 330), "dopamina", font("title", 42), fill=CORAL)
    paragraph(c, W // 2, y + 700, "Cada video nuevo le da al cerebro un pequeño premio (dopamina). "
              "El cerebro de un niño todavía se está formando y se acostumbra a recibir estímulos "
              "rápidos todo el tiempo.", 40, 960)
    done(c, 2, "03_un_premio_cada_segundo.png")


def slide_en_casa():
    c, y = base(3, ["Lo que se nota", ("en la casa", CORAL)])
    paste(c, shadowed(sprite("trex_durmiendo", height=330), (8, 10)), W // 2, y + 20, "mt")
    checklist(c, 100, y + 400, ["Le cuesta concentrarse en una cosa", "Todo lo demás le parece aburrido",
                                "Pataletas cuando le quitas la pantalla", "Duerme peor y más tarde",
                                "Juega y conversa menos"], 46, gap=1.7, max_w=900)
    paragraph(c, W // 2, H - 190, "¿Te suena alguna? No eres el único papá o mamá.", 40, 940, kind="body7")
    done(c, 3, "04_lo_que_se_nota.png")


def slide_expertos():
    c, y = base(4, ["Lo que dicen", ("los expertos", TEAL)])
    rounded(c, (70, y + 30, W - 70, y + 380), 36, fill=WHITE, outline=NAVY, width=6, shadow=(0, 12))
    draw_text(c, (W // 2, y + 90), "La OMS recomienda", font("title", 50), fill=NAVY)
    draw_text(c, (140, y + 180), "Menores de 2 años:", font("body7", 40), fill=NAVY, anchor="lm")
    draw_text(c, (W - 140, y + 180), "nada de pantallas", font("title", 40), fill=CORAL, anchor="rm")
    draw_text(c, (140, y + 270), "De 2 a 4 años:", font("body7", 40), fill=NAVY, anchor="lm")
    draw_text(c, (W - 140, y + 270), "máximo 1 hora al día", font("title", 40), fill=CORAL, anchor="rm")
    draw_text(c, (W // 2, y + 340), "y mientras menos, mejor", font("body", 32), fill=(80, 90, 115))
    paragraph(c, W // 2, y + 440, "Distintos estudios asocian el exceso de pantallas en la infancia con más "
              "problemas de atención, de lenguaje y de sueño.", 40, 940)
    paragraph(c, W // 2, y + 640, "El problema no es la tele: es el uso sin límite y sin final.", 40, 940,
              fill=CORAL, kind="body7")
    done(c, 4, "05_expertos.png")


def slide_antes():
    c, y = base(5, ["La tele de antes", ("era distinta", CORAL)], size=78)
    two_columns(c, y + 70, ("Scroll", ["No termina nunca", "Lo elige un algoritmo", "A cualquier hora",
                                       "Se va con ellos a la cama"], WHITE, "x"),
                ("Tele de antes", ["Los programas terminan", "Alguien eligió qué dar", "Tenía horario",
                                   "Se apagaba de noche"], WHITE, "ok"), 600)
    paragraph(c, W // 2, y + 720, "Ver tele era un momento del día. No el día entero.", 42, 940, kind="body7")
    done(c, 5, "06_la_tele_de_antes.png")


def slide_trex():
    c, y = base(6, ["Vuelve a", ("la tele de antes", TEAL)], size=84)
    screen = on_screen(cartoon("jack_and_the_beanstalk_1933_b", 6), "CH 03", "T-REX BITES TV")
    paste(c, tv_with(screen, 520), 300, y + 20, "mt")
    checklist(c, 590, y + 110, ["Canales con horario", "Programas que terminan", "Hora de dormir",
                                "Sin algoritmo ni scroll", "La manejan los papás"], 36, gap=1.6, max_w=440)
    paragraph(c, W // 2, y + 640, "T-Rex Bites convierte tu tele en una tele como la de antes: ustedes "
              "eligen qué se ve y a qué hora. A la hora de dormir, la tele se despide sola.", 38, 940)
    done(c, 6, "07_vuelve_a_la_tele_de_antes.png")


def slide_cta():
    c = canvas(W, H, NAVY)
    color_bars(c, (0, 0, W, 16))
    lg = logo(280)
    paste(c, lg, W // 2, 50, "mt")
    y = puffy(c, W // 2, 50 + lg.height + 30, [("Menos scroll,", CREAM), ("más infancia", YELLOW)], 100,
              max_w=1000)
    rex = shadowed(sprite("trex_saludando", height=300), (10, 12), color=DARK)
    paste(c, rex, 200, y + 190, "mm")
    rounded(c, (370, y + 50, W - 60, y + 310), 36, fill=YELLOW, outline=CREAM, width=6, shadow=(0, 12))
    bx = (370 + W - 60) // 2
    draw_text(c, (bx, y + 110), "Instalada en tu casa", font("body7", 38), fill=NAVY)
    draw_text(c, (bx, y + 160), f"en {CITY}", font("body7", 38), fill=NAVY)
    draw_text(c, (bx, y + 245), f"desde {PRICES['instalacion']}", font("title", 64), fill=NAVY)
    pill(c, W // 2, y + 420, SITE, 54, fill=CORAL)
    contact(c, W // 2, y + 540, 42, CREAM)
    paragraph(c, W // 2, H - 125, "Guárdalo y compártelo con otra mamá o papá", 34, 960, fill=CREAM,
              kind="body7")
    dots_dark(c, H - 40, 7)
    save(c, OUT + "08_menos_scroll_mas_infancia.png")


def main():
    slide_cover()
    slide_que_es()
    slide_premio()
    slide_en_casa()
    slide_expertos()
    slide_antes()
    slide_trex()
    slide_cta()


if __name__ == "__main__":
    main()

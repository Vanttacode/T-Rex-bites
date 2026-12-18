"""Sales campaign pieces (December–January): last week before Christmas,
founders' spots, "recommend and you both get an extra channel", summer holidays
and the T-REX BITES TV channel. Captions are in ../ventas/kit_de_ventas.md.

    python3 marketing/redes/make_ventas.py   ->  salida/ventas/
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (CITY, CORAL, CREAM, DEADLINE, NAVY, PRICES, TEAL, WHITE, YELLOW, canvas, contact,  # noqa: E402
                 draw_text, font, footer, logo, osd, paragraph, paste, pill, puffy, rounded, save, shadowed,
                 sprite)
from make_contenido import (PW, PH, SW, SH, card_piece, cartoon, finish, on_screen, schedule,  # noqa: E402
                            tv_piece)
from make_redes import channel_screen, checklist  # noqa: E402
import make_reels as R  # noqa: E402

FOUNDERS_TAKEN, FOUNDERS_TOTAL = 23, 50
V = "ventas/"
SITE = "trexbites.vercel.app"


def extra_channel_screen():
    s = channel_screen("regalo", "09")
    return s


def meter(c, cx, y, w, size=1.0):
    """The founders' meter: 23/50 and the bar."""
    h = round(250 * size)
    rounded(c, (cx - w // 2, y, cx + w // 2, y + h), 36, fill=WHITE, outline=NAVY, width=6, shadow=(10, 12))
    draw_text(c, (cx, y + round(95 * size)), f"{FOUNDERS_TAKEN}", font("title", round(130 * size)), fill=CORAL,
              anchor="rm")
    draw_text(c, (cx + 6, y + round(105 * size)), f"/{FOUNDERS_TOTAL} cupos", font("title", round(62 * size)),
              fill=NAVY, anchor="lm")
    bx0, bx1, by = cx - w // 2 + 50, cx + w // 2 - 50, y + round(180 * size)
    rounded(c, (bx0, by, bx1, by + 34), 17, fill=(240, 232, 210), outline=NAVY, width=4)
    fill_to = bx0 + round((bx1 - bx0) * FOUNDERS_TAKEN / FOUNDERS_TOTAL)
    rounded(c, (bx0, by, fill_to, by + 34), 17, fill=CORAL, outline=NAVY, width=4)
    return y + h


# ---------------------------------------------------------------- feed + stories
def recomienda(story):
    name = ("story" if story else "feed") + "_recomienda_canal_extra.png"
    tv_piece(V + name, ["Recomienda y", ("ganan los dos", CORAL), ("un canal extra", TEAL)],
             extra_channel_screen(),
             "Si un amigo pide su T-Rex Bites con tu nombre, a ti y a tu amigo les sumamos un canal más. "
             "Gratis, llega solo. Cada amigo es un canal más.",
             pill_text="Escribe tu nombre en su pedido", pill_color=YELLOW, story=story, left="REC", right="CH 09")


def fundadores(story):
    w, h = (SW, SH) if story else (PW, PH)
    c, y = card_piece(V + "x.png", ["Quedan", (f"{FOUNDERS_TOTAL - FOUNDERS_TAKEN} cupos", CORAL),
                                    ("de fundador", TEAL)], story=story, left="REC")
    y = meter(c, w // 2, y + (60 if story else 30), 820, 1.15 if story else 1.0)
    paste(c, shadowed(sprite("trex_guinando", height=330 if story else 250), (8, 10)), w // 2, y + 30, "mt")
    y += (330 if story else 250) + 50
    y = paragraph(c, w // 2, y, "Los primeros 50 clientes reciben gratis, de por vida, cada actualización "
                  "importante de T-Rex Bites. Se instalan solas de noche.", 46 if story else 38, 920, kind="body7")
    pill(c, w // 2, y + 70, "Toma tu cupo por WhatsApp", 44 if story else 38, fill=TEAL)
    finish(c, story)
    save(c, V + ("story" if story else "feed") + "_cupos_fundador.png")


def navidad_ultima(story):
    w, h = (SW, SH) if story else (PW, PH)
    c, y = card_piece(V + "x.png", ["Última semana", ("para Navidad", CORAL)], story=story, left="REC",
                      right="DIC 2026")
    paste(c, shadowed(sprite("trex_navidad", height=620 if story else 470), (10, 12)), w // 2, y + 30, "mt")
    y += (620 if story else 470) + 60
    rounded(c, (80, y, w - 80, y + (190 if story else 160)), 40, fill=YELLOW, outline=NAVY, width=8, shadow=(0, 12))
    draw_text(c, (w // 2, y + (95 if story else 80)), f"Pedidos hasta el {DEADLINE}",
              font("title", 72 if story else 60), fill=NAVY)
    y += (190 if story else 160) + 50
    paragraph(c, w // 2, y, f"La instalamos en tu casa antes del 24, en {CITY}. Si es sorpresa, "
              "lo coordinamos todo con ustedes.", 44 if story else 36, 920, kind="body7")
    finish(c, story)
    save(c, V + ("story" if story else "feed") + "_ultima_semana_navidad.png")


def vacaciones(story):
    w, h = (SW, SH) if story else (PW, PH)
    c, y = card_piece(V + "x.png", ["Vacaciones", ("con horario", TEAL)], story=story, right="CH 02")
    rows = [("08:30", "Dibujos de la mañana", None), ("10:00", "Fin: ¡a jugar afuera!", CORAL),
            ("13:30", "Película del día", None), ("15:00", "Fin: siesta o plaza", CORAL),
            ("18:00", "Música para bailar", None), ("20:30", "Fin de transmisiones", CORAL)]
    bottom = y + (1000 if story else 760)
    schedule(c, (70, y + 30, w - 70, bottom), rows, 44 if story else 38)
    paragraph(c, w // 2, bottom + 40, "Ustedes ponen los horarios. Cuando se acaba el programa, la tele "
              "se despide sola.", 44 if story else 34, 920, kind="body7")
    finish(c, story)
    save(c, V + ("story" if story else "feed") + "_vacaciones_con_horario.png")


def trexbites_tv(story):
    tv_piece(V + ("story" if story else "feed") + "_canal_trexbites_tv.png",
             ["Un canal nuevo", ("cada semana", CORAL)],
             on_screen(cartoon("jack_and_the_beanstalk_1933_b", 6), "CH 03", "T-REX BITES TV"),
             None, checks=["T-REX BITES TV: lo programamos nosotros y se renueva solo",
                           "Comerciales, miniseries y programas educativos de T-Rex",
                           "Más 2 canales que arman ustedes"],
             story=story, right="CH 03")


def privada(story):
    w, h = (SW, SH) if story else (PW, PH)
    c, y = card_piece(V + "x.png", ["Una tele que", ("manejan ustedes", CORAL)], story=story)
    paste(c, shadowed(sprite("trex_control", height=420 if story else 300), (8, 10)), w // 2, y + 30, "mt")
    y += (420 if story else 300) + 60
    checklist(c, 110, y, ["Varios canales con horario", "Hora de dormir y límite diario",
                          "Nadie de afuera puede entrar", "No necesita internet para funcionar",
                          "Hecha e instalada en " + CITY], 46 if story else 38, gap=1.6, max_w=860)
    finish(c, story)
    save(c, V + ("story" if story else "feed") + "_la_manejan_ustedes.png")


# ---------------------------------------------------------------- reel: recomienda
def reel_recomienda():
    W, H = R.W, R.H
    head = R.title_layer(["¿Ya tienen", ("T-Rex Bites?", CORAL)], 110)
    rex = shadowed(sprite("trex_saludando", height=760), (12, 14))

    def s1(f):
        c = canvas(W, H)
        R.vhs(c, f, left="REC", right="CH 09")
        R.pop(c, head, W // 2, 470, R.prog(f, 2, 18))
        R.slide(c, rex, W // 2, 1180 - abs(np.sin(f / 8)) * 24, R.prog(f, 14, 16), dy=500)
        return c

    tv = R.TV(980)
    screen = tv.render(tv.still(extra_channel_screen()))
    t2 = R.title_layer(["Recomienda y", ("ganan los dos", CORAL)], 104)
    p2 = R.pill_layer("un canal extra 🎁".replace(" 🎁", ""), 64, TEAL)

    def s2(f):
        c = canvas(W, H)
        R.vhs(c, f + 96, left="REC", right="CH 09")
        R.pop(c, t2, W // 2, 380, R.prog(f, 0, 16))
        R.slide(c, screen, W // 2, 1050, R.prog(f, 8, 16), dy=500)
        R.pop(c, p2, W // 2, 1600, R.prog(f, 26, 14))
        return c

    steps = [("1", "Comparte T-Rex Bites", TEAL), ("2", "Tu amigo pone tu nombre", CORAL),
             ("3", "Los dos suman un canal", YELLOW)]
    t3 = R.title_layer([("Así de fácil", NAVY)], 100)
    rows = [R.layer(lambda im, n=n, txt=txt, col=col: (
        pill(im, 120, 80, n, 70, fill=col, color=NAVY if col == YELLOW else CREAM),
        draw_text(im, (230, 80), txt, font("title", 62), fill=NAVY, anchor="lm")), h=180)
        for n, txt, col in steps]

    def s3(f):
        c = canvas(W, H)
        R.vhs(c, f + 222, left="REC", right="CH 09")
        R.pop(c, t3, W // 2, 420, R.prog(f, 0, 14))
        for i, row in enumerate(rows):
            R.slide(c, row, 90 + row.width // 2, 760 + i * 260, R.prog(f, 10 + i * 12, 14), dx=-600, dy=0)
        return c

    return R.encode("reel_4_recomienda_canal_extra", [(96, s1), (120, s2), (120, s3), (140, lambda f: R.cta(f, 470))],
                    music_start=20)


def main():
    for story in (False, True):
        recomienda(story)
        fundadores(story)
        navidad_ultima(story)
        vacaciones(story)
        trexbites_tv(story)
        privada(story)
    reel_recomienda()
    flyer_grupos()
    flyer_navidad()
    campaign_7()


if __name__ == "__main__" and len(sys.argv) == 1:
    main()


# ---------------------------------------------------------------- Facebook group flyer
def flyer_grupos():
    """Scroll-stopper for Facebook groups: dark background, one big question."""
    from PIL import ImageDraw
    from kit import color_bars, osd as _osd, tv_with
    W, H = 1080, 1350
    c = canvas(W, H, NAVY)
    d = ImageDraw.Draw(c)
    # faint scanlines over the whole background
    for y in range(0, H, 6):
        d.line((0, y, W, y), fill=(28, 38, 70, 255), width=2)
    color_bars(c, (0, 0, W, 16))
    # the hook
    y = puffy(c, W // 2, 60, [("¿Peleas para", CREAM), ("apagar la tele?", YELLOW)], 100, max_w=980)
    paragraph(c, W // 2, y + 6, "Esta tele se despide sola a la hora de dormir.", 42, 960, fill=CREAM, kind="body7")
    # the TV showing bedtime
    scr = Image.new("RGBA", (1280, 1100), (14, 20, 44, 255))
    color_bars(scr, (0, 0, 1280, 70))
    paste(scr, sprite("trex_durmiendo", height=640), 640, 560)
    green = (190, 255, 170)
    _osd(scr, (60, 120), "20:30", 96, green)
    _osd(scr, (1220, 120), "CH 03", 96, green, anchor="rt")
    _osd(scr, (640, 1040), "¡BUENAS NOCHES!", 92, green, anchor="mb")
    tv = shadowed(tv_with(scr, 580), (14, 16), color=(6, 10, 26))
    ty = y + 70
    paste(c, tv, W // 2 - 110, ty, "mt")
    # price sticker, tilted
    st = Image.new("RGBA", (360, 360), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    sd.ellipse((14, 20, 346, 352), fill=(6, 10, 26, 255))
    sd.ellipse((8, 8, 340, 340), fill=CORAL + (255,), outline=NAVY + (255,), width=8)
    draw_text(st, (174, 112), "desde", font("body7", 40), fill=CREAM)
    draw_text(st, (174, 178), PRICES["instalacion"], font("title", 70), fill=CREAM, stroke=4, stroke_fill=NAVY)
    draw_text(st, (174, 250), "pago único", font("body7", 34), fill=CREAM)
    paste(c, st.rotate(12, resample=Image.BICUBIC, expand=True), 860, ty + 400)
    # three short benefits
    by = ty + tv.height + 10
    items = ["Canales con horario", "La manejan los papás", "Sin internet"]
    from kit import text_size
    ws = [text_size(t, font("title", 30))[0] + 40 for t in items]
    gap = (W - 80 - sum(ws)) / 2
    xs, x = [], 40
    for w_ in ws:
        xs.append(round(x + w_ / 2))
        x += w_ + gap
    for i, t in enumerate(items):
        pill(c, xs[i], by + 30, t, 30, fill=[TEAL, YELLOW, CORAL][i],
             color=NAVY if i == 1 else CREAM, pad=(20, 14))
    # call to action
    cy = by + 95
    rounded(c, (60, cy, W - 60, cy + 170), 40, fill=YELLOW, outline=CREAM, width=6, shadow=(0, 12))
    draw_text(c, (W // 2, cy + 52), "Mira cómo funciona en", font("body7", 40), fill=NAVY)
    draw_text(c, (W // 2, cy + 115), SITE, font("title", 76), fill=NAVY)
    draw_text(c, (W // 2, cy + 212), f"Te la instalamos en {CITY} · Navidad: pedidos hasta el 20/12",
              font("body7", 30), fill=CREAM)
    color_bars(c, (0, H - 16, W, H))
    save(c, V + "flyer_grupos_facebook.png")


def flyer_navidad():
    """Facebook groups, Christmas: an original gift — their own channel with their name."""
    import random
    from PIL import ImageDraw
    from kit import color_bars, text_size, tv_with
    W, H = 1080, 1350
    c = canvas(W, H, NAVY)
    d = ImageDraw.Draw(c)
    rnd = random.Random(7)
    for _ in range(110):  # snow, kept away from the small text
        x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.choice([3, 4, 5, 7])
        if 245 < y < 320 or y > 1285 or 1015 < y < 1080:
            continue
        d.ellipse((x - r, y - r, x + r, y + r), fill=(235, 240, 255, rnd.choice([70, 110, 160])))
    color_bars(c, (0, 0, W, 16))
    y = puffy(c, W // 2, 52, [("El regalo de Navidad", CREAM), ("más original", YELLOW)], 92, max_w=1000)
    paragraph(c, W // 2, y + 4, "Su propia tele, con un canal que lleva su nombre.", 42, 980, fill=CREAM,
              kind="body7")
    ty = y + 80
    tv = shadowed(tv_with(channel_screen("Martina", "07"), 600), (14, 16), color=(6, 10, 26))
    paste(c, tv, W // 2 - 90, ty, "mt")
    rex = shadowed(sprite("trex_navidad", height=430), (10, 12), color=(6, 10, 26))
    paste(c, rex, W - 175, ty + tv.height - 10, "mb")
    # gift tag sticker
    st = Image.new("RGBA", (380, 200), (0, 0, 0, 0))
    rounded(st, (6, 6, 366, 180), 34, fill=CORAL, outline=CREAM, width=6, shadow=(8, 10))
    draw_text(st, (186, 64), "Incluye tarjeta", font("title", 40), fill=CREAM)
    draw_text(st, (186, 120), "de regalo impresa", font("title", 40), fill=CREAM)
    paste(c, st.rotate(8, resample=Image.BICUBIC, expand=True), W - 210, ty + 90)
    by = ty + tv.height + 14
    items = ["Su canal y su logo", "Comerciales con su nombre", "Hora de dormir"]
    ws = [text_size(t, font("title", 30))[0] + 40 for t in items]
    gap = (W - 80 - sum(ws)) / 2
    x = 40
    for i, t in enumerate(items):
        pill(c, round(x + ws[i] / 2), by + 30, t, 30, fill=[TEAL, YELLOW, CORAL][i],
             color=NAVY if i == 1 else CREAM, pad=(20, 14))
        x += ws[i] + gap
    cy = by + 95
    rounded(c, (60, cy, W - 60, cy + 170), 40, fill=YELLOW, outline=CREAM, width=6, shadow=(0, 12))
    draw_text(c, (W // 2, cy + 52), "Mira cómo es y pídela en", font("body7", 40), fill=NAVY)
    draw_text(c, (W // 2, cy + 115), SITE, font("title", 76), fill=NAVY)
    draw_text(c, (W // 2, cy + 212), f"Pedidos hasta el 20/12 · La instalamos antes del 24 en {CITY}",
              font("body7", 30), fill=CREAM)
    color_bars(c, (0, H - 16, W, H))
    save(c, V + "flyer_navidad_facebook.png")


# ---------------------------------------------------------------- last Christmas slots
XMAS_SLOTS = 7


def gift(size, color=CORAL, ribbon=YELLOW):
    """A little gift box."""
    from PIL import ImageDraw
    g = Image.new("RGBA", (size + 8, size + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    s, b = size, max(3, size // 14)
    d.rounded_rectangle((8, size * 0.32 + 10, s + 8, s + 10), s // 10, fill=NAVY)  # shadow
    d.rounded_rectangle((0, size * 0.32, s, s), s // 10, fill=color, outline=NAVY, width=b)
    d.rounded_rectangle((-2 + s * 0.02, size * 0.22, s * 0.98 + 2, size * 0.42), s // 12, fill=color, outline=NAVY,
                        width=b)
    d.rectangle((s * 0.42, size * 0.22, s * 0.58, s - b), fill=ribbon, outline=NAVY, width=b)
    d.ellipse((s * 0.18, 0, s * 0.5, size * 0.26), outline=NAVY, fill=ribbon, width=b)
    d.ellipse((s * 0.5, 0, s * 0.82, size * 0.26), outline=NAVY, fill=ribbon, width=b)
    return g


def gifts_row(c, cy, n, size, max_w):
    colors = [CORAL, TEAL, YELLOW]
    gap = min(30, (max_w - n * size) // max(1, n - 1))
    total = n * size + (n - 1) * gap
    x = (c.width - total) // 2
    for i in range(n):
        col = colors[i % 3]
        paste(c, gift(size, col, CREAM if col == YELLOW else YELLOW), x + size // 2, cy)
        x += size + gap


def snow(c, seed=7, n=110, skip=()):
    import random
    from PIL import ImageDraw
    d = ImageDraw.Draw(c)
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, r = rnd.randint(0, c.width), rnd.randint(0, c.height), rnd.choice([3, 4, 5, 7])
        if any(a < y < b for a, b in skip):
            continue
        d.ellipse((x - r, y - r, x + r, y + r), fill=(235, 240, 255, rnd.choice([70, 110, 160])))


def ultimos_cupos(story=False, name=None):
    from kit import color_bars, tv_with
    W, H = (SW, SH) if story else (PW, PH)
    k = 1.15 if story else 0.9
    c = canvas(W, H, NAVY)
    top = 120 if story else 40
    snow(c, n=150 if story else 70, skip=((top + 250 * k, top + 330 * k), (H - 420, H)))
    color_bars(c, (0, 0, W, 16))
    y = puffy(c, W // 2, top, [("¡Últimos", CREAM), (f"{XMAS_SLOTS} cupos!", YELLOW)], round(118 * k), max_w=1000)
    y = paragraph(c, W // 2, y, "para tenerla antes de Navidad", round(46 * k), 980, fill=CREAM, kind="body7")
    gifts_row(c, y + round(75 * k), XMAS_SLOTS, round(104 * k), 960)
    ty = y + round(150 * k)
    tvw = 640 if story else 480
    tv = shadowed(tv_with(channel_screen("Martina", "07"), tvw), (14, 16), color=(6, 10, 26))
    paste(c, tv, W // 2 - round(90 * k), ty, "mt")
    rex = shadowed(sprite("trex_navidad", height=round(380 * k)), (10, 12), color=(6, 10, 26))
    paste(c, rex, W - round(160 * k), ty + tv.height - 10, "mb")
    y = ty + tv.height + round(18 * k)
    y = paragraph(c, W // 2, y, "Su propia tele, con un canal que lleva su nombre. Instalada en tu casa antes del 24.",
                  round(36 * k), 960, fill=CREAM, kind="body7")
    cy = y + round(20 * k)
    hh = round(165 * k)
    rounded(c, (60, cy, W - 60, cy + hh), 40, fill=YELLOW, outline=CREAM, width=6, shadow=(0, 12))
    draw_text(c, (W // 2, cy + round(50 * k)), "Pedidos hasta el 20 de diciembre en", font("body7", round(38 * k)),
              fill=NAVY)
    draw_text(c, (W // 2, cy + round(112 * k)), SITE, font("title", round(72 * k)), fill=NAVY)
    contact(c, W // 2, cy + hh + round(62 * k), round(40 * k), CREAM)
    color_bars(c, (0, H - 16, W, H))
    save(c, V + (name or (("story" if story else "feed") + "_ultimos_7_cupos.png")))


def reel_ultimos_cupos():
    from kit import color_bars
    W, H = R.W, R.H

    def night(f, seed=0):
        c = canvas(W, H, NAVY)
        snow(c, seed=7 + (f // 6) % 3, n=150)
        color_bars(c, (0, 0, W, 16))
        color_bars(c, (0, H - 16, W, H))
        return c

    t1 = R.title_layer([("¿Todavía sin", CREAM), ("regalo de Navidad?", YELLOW)], 100)
    rex = shadowed(sprite("trex_navidad", height=820), (12, 14), color=(6, 10, 26))

    def s1(f):
        c = night(f)
        R.pop(c, t1, W // 2, 430, R.prog(f, 2, 16))
        R.slide(c, rex, W // 2, 1250 - abs(np.sin(f / 8)) * 24, R.prog(f, 12, 16), dy=600)
        return c

    tv = R.TV(980)
    screen = tv.render(tv.still(channel_screen("Martina", "07")))
    t2 = R.title_layer([("Regálale", CREAM), ("su propio canal", YELLOW)], 104)
    p2 = R.pill_layer("con su nombre", 64, CORAL)

    def s2(f):
        c = night(f)
        R.pop(c, t2, W // 2, 380, R.prog(f, 0, 16))
        R.slide(c, screen, W // 2, 1060, R.prog(f, 8, 16), dy=600)
        R.pop(c, p2, W // 2, 1620, R.prog(f, 26, 14))
        return c

    t3 = R.title_layer([("¡Últimos", CREAM), (f"{XMAS_SLOTS} cupos!", YELLOW)], 150)
    gifts = [shadowed(gift(220, col, CREAM if col == YELLOW else YELLOW), (0, 0)) for col in
             [CORAL, TEAL, YELLOW, CORAL, TEAL, YELLOW, CORAL]]
    pos = [(250, 980), (540, 980), (830, 980), (250, 1250), (540, 1250), (830, 1250), (540, 1520)]
    t3b = R.text_layer("para tenerla antes del 24", 54, kind="body7", color=CREAM)

    def s3(f):
        c = night(f)
        R.pop(c, t3, W // 2, 470, R.prog(f, 0, 16))
        R.slide(c, t3b, W // 2, 730, R.prog(f, 10, 12), dy=40)
        for i, (g, (x, y)) in enumerate(zip(gifts, pos)):
            R.pop(c, g, x, y, R.prog(f, 16 + i * 6, 12))
        return c

    t4 = R.title_layer([("Pedidos hasta el", CREAM), ("20 de diciembre", YELLOW)], 100)
    site = R.pill_layer(SITE, 66, CORAL)
    wa = R.layer(lambda im: contact(im, W // 2, 60, 50, CREAM), h=140)
    lg = logo(560)

    def s4(f):
        c = night(f)
        R.pop(c, lg, W // 2, 560, R.prog(f, 0, 18))
        R.pop(c, t4, W // 2, 1130, R.prog(f, 12, 14))
        R.pop(c, site, W // 2, 1440, R.prog(f, 24, 14))
        R.slide(c, wa, W // 2, 1600, R.prog(f, 32, 12), dy=40)
        return c

    return R.encode("reel_5_ultimos_7_cupos", [(90, s1), (110, s2), (130, s3), (150, s4)], music_start=30)


def campaign_7():
    ultimos_cupos(False)
    ultimos_cupos(True)
    ultimos_cupos(False, "flyer_ultimos_7_cupos_facebook.png")
    reel_ultimos_cupos()


if __name__ == "__main__" and "cupos7" in sys.argv:
    campaign_7()

if __name__ == "__main__" and "flyer" in sys.argv:
    flyer_navidad()

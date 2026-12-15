"""A month of content: 20 feed posts (1080x1350) and 20 stories (1080x1920),
in the same look as make_redes.py. Captions are in contenido_20.md.

    python3 marketing/redes/make_contenido.py   ->  salida/publicaciones/  salida/historias_20/
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (CITY, CORAL, CREAM, DEADLINE, NAVY, OUT, PHONE, PRICES, ROOT, TEAL, WHITE, YELLOW,  # noqa: E402
                 canvas, color_bars, contact, cover, draw_text, fit, font, footer, logo, osd, paragraph, paste,
                 pill, puffy, qr, rounded, save, shadowed, sprite, test_card, text_size, tv_with, whatsapp_url, wrap)
from make_redes import channel_screen, check, checklist, frame, price_card, PLANS  # noqa: E402

HERE = Path(__file__).resolve().parent
MEDIA = ROOT / "system" / "media"
REF = HERE.parent / "referencias"
DIBUJOS = HERE / "dibujos"
SCRATCH = OUT / ".cuadros"
GREY = (60, 70, 95)
PW, PH, SW, SH = 1080, 1350, 1080, 1920


# ---------------------------------------------------------------- what goes on the TV
def cartoon(name, second=3.0):
    SCRATCH.mkdir(parents=True, exist_ok=True)
    out = SCRATCH / f"dib_{name}_{second}.png"
    if not out.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(second), "-i", str(DIBUJOS / f"{name}.mp4"),
                        "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGBA")


def pantalla(name):
    return Image.open(MEDIA / f"{name}.png").convert("RGBA")


def noise(seed=3):
    rng = np.random.default_rng(seed)
    g = rng.integers(40, 255, (270, 320), dtype=np.uint8)
    im = Image.fromarray(g).resize((1280, 1080), Image.NEAREST).convert("RGBA")
    d = ImageDraw.Draw(im)
    for _ in range(4):
        y = int(rng.integers(0, 1080))
        d.rectangle((0, y, 1280, y + int(rng.integers(20, 70))), fill=(230, 230, 230, 255))
    return im


def on_screen(im, ch=None, label=None):
    """The TV's own green text over a picture."""
    im = cover(im, 1280, 1100)
    if ch:
        osd(im, (1230, 50), ch, 96, (190, 255, 170), anchor="rt")
    if label:
        osd(im, (60, 1050), label, 70, (190, 255, 170), anchor="lb")
    return im


def with_message(im, text):
    im = cover(im, 1280, 1100)
    rounded(im, (110, 760, 1170, 960), 40, fill=YELLOW, outline=NAVY, width=10, shadow=(0, 12))
    draw_text(im, (640, 860), text, font("title", 96), fill=NAVY)
    return im


# ---------------------------------------------------------------- shared pieces
def vhs(c, left="PLAY", right="CH 03", y=34, size=46):
    osd(c, (44, y), left, size, NAVY, glow=False, icon="rec" if left.startswith("REC") else "play")
    osd(c, (c.width - 44, y), right, size, NAVY, anchor="rt", glow=False)


def body_height(text=None, checks=None, size=38, width=900, pill_text=None):
    h = 0
    if text:
        h += sum(len(wrap(p, font("body7", size), width)) for p in text.split("\n")) * round(size * 1.25)
    if checks:
        h += sum(round(size * 1.5 + (len(wrap(i, font("body", size), width - 80)) - 1) * size * 1.18)
                 for i in checks)
    if pill_text:
        h += 120
    return h


def flow(c, y, text=None, checks=None, size=38, width=900, pill_text=None, pill_color=CORAL):
    if text:
        y = paragraph(c, c.width // 2, y, text, size, width, kind="body7", line=1.25)
    if checks:
        x = (c.width - width) // 2 + 20
        y = checklist(c, x, y + 6, checks, size, gap=1.5, max_w=width - 80)
    if pill_text:
        pill(c, c.width // 2, y + 60, pill_text, 40, fill=pill_color)
        y += 120
    return y


def tv_piece(path, title, screen, text=None, checks=None, pill_text=None, pill_color=CORAL, story=False,
             left="PLAY", right="CH 03", sticker=0, rex=None, size=None):
    """Title, a TV showing `screen`, a short text and the WhatsApp footer.
    sticker: empty height left for an Instagram sticker (poll, question, quiz…)."""
    w, h = (SW, SH) if story else (PW, PH)
    c = canvas(w, h)
    top = 150 if story else 34
    vhs(c, left, right, y=top)
    y = puffy(c, w // 2, top + (100 if story else 66), title, size or (100 if story else 84), max_w=w - 100)
    size_t = 46 if story else 38
    bottom = (1770 if story else 1235) - sticker
    room = bottom - y - 30 - body_height(text, checks, size_t, 920, pill_text) - 20
    tv_w = min(980 if story else 700, int(room * 1371 / 1467))
    tv = tv_with(screen, tv_w)
    paste(c, tv, w // 2, y + 20, "mt")
    if rex:
        paste(c, shadowed(sprite(rex, height=round(tv.height * 0.30)), (8, 10)), w // 2 - tv_w // 2 + 40,
              y + 20 + tv.height + 30, "mb")
    y = flow(c, y + 40 + tv.height, text, checks, size_t, 920, pill_text, pill_color)
    finish(c, story)
    save(c, path)


def finish(c, story):
    if story:
        footer(c, 1790)
    else:
        footer(c, 1252)


def card_piece(path, title, story=False, left="PLAY", right="CH 03", size=None):
    """A blank piece with the header; returns (canvas, y where the content starts)."""
    w, h = (SW, SH) if story else (PW, PH)
    c = canvas(w, h)
    top = 150 if story else 34
    vhs(c, left, right, y=top)
    y = puffy(c, w // 2, top + (100 if story else 66), title, size or (100 if story else 84), max_w=w - 100)
    return c, y


def phone_shot(name, height):
    """A screenshot of the phone remote inside a phone frame."""
    shot = Image.open(REF / f"{name}.png").convert("RGBA")
    k = height / shot.height
    shot = shot.resize((round(shot.width * k), height), Image.LANCZOS)
    pad = round(height * 0.035)
    out = Image.new("RGBA", (shot.width + pad * 2, height + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((0, 0, out.width - 1, out.height - 1), pad * 2.2, fill=NAVY)
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), pad * 1.6, fill=255)
    out.paste(shot, (pad, pad), mask)
    return shadowed(out, (10, 12))


def screenshot(name, width):
    shot = Image.open(REF / f"{name}.png").convert("RGBA")
    shot = shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS)
    out = Image.new("RGBA", (width + 12, shot.height + 12), NAVY + (255,))
    out.paste(shot, (6, 6))
    return shadowed(out, (10, 12))


def schedule(c, box, rows, size=40):
    """A TV guide: time in VHS letters, program in Fredoka."""
    x0, y0, x1, y1 = box
    rounded(c, box, 34, fill=WHITE, outline=NAVY, width=5, shadow=(0, 10))
    step = (y1 - y0 - 40) / len(rows)
    d = ImageDraw.Draw(c)
    for i, (hour, what, color) in enumerate(rows):
        cy = round(y0 + 20 + step * (i + 0.5))
        osd(c, (x0 + 40, cy), hour, round(size * 1.3), TEAL, anchor="lm", glow=False)
        draw_text(c, (x0 + 40 + size * 3.6, cy), what, font("title", size), fill=color or NAVY, anchor="lm")
        if i < len(rows) - 1:
            yy = round(y0 + 20 + step * (i + 1))
            for x in range(x0 + 30, x1 - 30, 22):
                d.line([(x, yy), (x + 10, yy)], fill=(225, 214, 188), width=3)


def two_columns(c, y, left, right, h, story=False):
    """'Antes' vs 'Ahora' comparison."""
    w = c.width
    gap = 30
    cw = (w - 100 - gap) // 2
    size = 46 if story else 40
    for k, (head, items, fill, mark) in enumerate((left, right)):
        x0 = 50 + k * (cw + gap)
        rounded(c, (x0, y, x0 + cw, y + h), 34, fill=fill, outline=NAVY, width=5, shadow=(0, 10))
        pill(c, x0 + cw // 2, y, head, size + 6, fill=CORAL if k == 0 else TEAL, pad=(34, 14))
        yy = y + 80
        for item in items:
            m = round(size * 1.05)
            if k:
                check(c, x0 + 30, yy + 2, m, TEAL)
            else:
                d = ImageDraw.Draw(c)
                d.ellipse((x0 + 30, yy + 2, x0 + 30 + m, yy + 2 + m), fill=CORAL, outline=NAVY, width=3)
                q = m * 0.3
                for a, b in (((x0 + 30 + q, yy + 2 + q), (x0 + 30 + m - q, yy + 2 + m - q)),
                             ((x0 + 30 + m - q, yy + 2 + q), (x0 + 30 + q, yy + 2 + m - q))):
                    d.line([a, b], fill=CREAM, width=max(4, m // 8))
            for ln in wrap(item, font("body", size), cw - 110):
                draw_text(c, (x0 + 84, yy + 4), ln, font("body", size), fill=NAVY, anchor="lt")
                yy += round(size * 1.2)
            yy += round(size * 0.75)


def sticker_box(c, y, h, hint):
    """A dashed area for an Instagram sticker, with a hint (delete it before posting? no: it is subtle)."""
    d = ImageDraw.Draw(c)
    x0, x1 = 140, c.width - 140
    for x in range(x0, x1, 34):
        d.line([(x, y), (x + 16, y)], fill=(210, 196, 165), width=4)
        d.line([(x, y + h), (x + 16, y + h)], fill=(210, 196, 165), width=4)
    draw_text(c, (c.width // 2, y + h // 2), hint, font("body7", 30), fill=(190, 176, 145))


def qa(c, y, q, a, story=False):
    size = 44 if story else 38
    w = c.width
    lines = wrap(q, font("title", size + 8), w - 240)
    qh = len(lines) * round((size + 8) * 1.15) + 50
    rounded(c, (60, y, w - 60, y + qh), 34, fill=TEAL, outline=NAVY, width=5, shadow=(0, 10))
    yy = y + 25
    for ln in lines:
        draw_text(c, (w // 2, yy), ln, font("title", size + 8), fill=CREAM, anchor="mt")
        yy += round((size + 8) * 1.15)
    return paragraph(c, w // 2, y + qh + 40, a, size, w - 180, kind="body7", line=1.28)


# ---------------------------------------------------------------- the 20 posts
def posts():
    P = "publicaciones/"
    tv_piece(P + "01_la_tele_de_antes.png", ["La tele de antes,", ("en tu living", CORAL)],
             on_screen(cartoon("balloon_land_1935_b"), "CH 02", "DIBUJOS"),
             "Canales con horario, dibujos clásicos y comerciales que enseñan. Se prende y ya hay algo dando.",
             right="CH 02")

    c, y = card_piece(P + "02_antes_y_ahora.png", ["Antes y", ("ahora", CORAL)])
    two_columns(c, y + 40, ("Pantallas hoy", ["Videos sin fin", "El algoritmo elige", "Nunca se acaba",
                                              "Pelea para apagar"], WHITE, "×"),
                ("T-Rex Bites", ["Programación con horario", "Tú eliges lo que se ve", "Fin de transmisiones",
                                 "Se apaga sola"], (227, 246, 241), "✓"), 470)
    draw_text(c, (540, y + 620), "La tele de antes, para tus hijos de hoy", font("title", 44), fill=NAVY)
    finish(c, False)
    save(c, P + "02_antes_y_ahora.png")

    c, y = card_piece(P + "03_un_dia_en_el_canal.png", ["Un día en", ("el canal 2", TEAL)], right="CH 02")
    schedule(c, (70, y + 30, 1010, 1190), [("07:30", "Dibujos de la mañana", None), ("08:10", "Tanda: Dientes fuertes", None),
                                           ("13:00", "Película del día", None), ("17:30", "Música para bailar", None),
                                           ("19:45", "Tanda: Manos limpias", None),
                                           ("20:30", "Fin de transmisiones", CORAL)], 40)
    finish(c, False)
    save(c, P + "03_un_dia_en_el_canal.png")

    c, y = card_piece(P + "04_privada_en_tu_casa.png", ["Privada y", ("dentro de tu casa", CORAL)])
    paste(c, shadowed(sprite("trex_guinando", height=300), (8, 10)), 540, y + 30, "mt")
    checklist(c, 110, y + 370, ["Funciona en tu casa, sin internet", "Nadie de afuera puede entrar",
                                "Se maneja solo desde el WiFi de tu casa, con PIN de papás",
                                "Ustedes deciden y cambian todo", "Sin cuentas, sin nube, sin anuncios"], 40,
              gap=1.55, max_w=860)
    finish(c, False)
    save(c, P + "04_privada_en_tu_casa.png")

    c, y = card_piece(P + "05_que_computador_sirve.png", ["¿Qué computador", ("sirve?", TEAL)])
    y = checklist(c, 120, y + 50, ["PC o notebook de 64 bits (de 2008 en adelante)", "2 GB de RAM (4 GB ideal)",
                                   "Disco de 32 GB o más", "Salida HDMI o adaptador",
                                   "Lo revisamos al retirarlo"], 46, gap=1.7, max_w=840)
    paragraph(c, 540, y + 20, "Se borra todo lo que tiene: respalda tus fotos antes.", 34, 900, kind="body7",
              fill=GREY)
    pill(c, 540, y + 140, f"¿No tienes? Kit desde {PRICES['kit']}", 40, fill=YELLOW, color=NAVY)
    finish(c, False)
    save(c, P + "05_que_computador_sirve.png")

    tv_piece(P + "06_hora_de_dormir.png", ["A la hora de dormir,", ("se despide sola", CORAL)],
             pantalla("fin_transmision"),
             "Aparece “Fin de transmisiones” y la tele se apaga. Sin pataletas: la tele también se fue a dormir.",
             right="20:30")

    for i, (name, sec, title, text) in enumerate([
        ("manos_limpias", 4, ["Comerciales que", ("enseñan", CORAL)],
         "“Manos limpias”: el T-Rex se lava las manos antes de comer. Lo ven entre programa y programa."),
        ("dientes_fuertes", 5, ["Dientes", ("fuertes", TEAL)],
         "Un comercial de 12 segundos que les recuerda lavarse los dientes. Mejor que repetirlo 10 veces."),
        ("combustible_dinosaurio", 5, ["Combustible", ("de dinosaurio", CORAL)],
         "Frutas y verduras para tener energía. Los hábitos entran mejor cantando con el T-Rex."),
        ("mover_la_cola", 6, ["¡A mover", ("la cola!", TEAL)],
         "Una pausa para bailar y moverse. Y si quieres, hacemos uno con el nombre de tu hijo."),
    ]):
        tv_piece(P + f"{7 + i:02d}_comercial_{name}.png", title,
                 on_screen(frame(name, sec), "TANDA"), text, left="REC", right="TANDA")

    c, y = card_piece(P + "11_control_en_el_celular.png", ["Tu celular es", ("el control", TEAL)])
    paste(c, phone_shot("control_celular", 700), 330, y + 30, "mt")
    checklist(c, 590, y + 90, ["Cambiar canal", "Volumen", "Apagar en 30, 60 o 90 min", "Guía de canales",
                               "Mensaje a la tele"], 36, gap=1.65, max_w=420)
    finish(c, False)
    save(c, P + "11_control_en_el_celular.png")

    c, y = card_piece(P + "12_panel_de_los_papas.png", ["El panel de", ("los papás", CORAL)])
    paste(c, screenshot("panel_channels", 960), 540, y + 40, "mt")
    checklist(c, 130, y + 680, ["Subes videos desde el celular o un pendrive", "Armas la semana arrastrando",
                                "Hora de dormir y límite por día"], 36, gap=1.5, max_w=820)
    finish(c, False)
    save(c, P + "12_panel_de_los_papas.png")

    tv_piece(P + "13_mensaje_a_la_tele.png", ["Mensaje", ("a la tele", TEAL)],
             with_message(cartoon("the_little_stranger_1936_b"), "¡A comer!"),
             "Escribes desde el celular y aparece en la tele. Funciona mejor que gritar desde la cocina.")

    c, y = card_piece(P + "14_de_donde_sale_el_contenido.png", ["¿De dónde sale", ("lo que se ve?", CORAL)])
    y = checklist(c, 110, y + 50, ["Lo que tu familia ya tiene: videos, DVD, lo que compraron",
                                   "Dibujos clásicos y contenido de uso libre",
                                   "Comerciales, cortinillas y música T-Rex, hechos por nosotros"], 40,
                  gap=1.6, max_w=860)
    rounded(c, (80, y + 20, 1000, y + 200), 30, fill=WHITE, outline=NAVY, width=4)
    paragraph(c, 540, y + 50, "No vendemos ni descargamos contenido de terceros. Organizamos y programamos "
              "lo tuyo.", 32, 840, kind="body7", fill=GREY)
    finish(c, False)
    save(c, P + "14_de_donde_sale_el_contenido.png")

    tv_piece(P + "15_dibujos_clasicos.png", ["Dibujos", ("clásicos", YELLOW)],
             on_screen(cartoon("somewhere_in_dreamland_1936", 4), "CH 05", "PELÍCULA"),
             "Joyitas de los años 30, de uso libre, con los colores de la tele de antes.", right="CH 05")

    c, y = card_piece(P + "16_sin_computador.png", ["¿No tienes", ("computador?", CORAL)])
    paste(c, tv_with(on_screen(pantalla("bienvenida")), 560), 540, y + 30, "mt")
    price_card(c, (70, y + 680, 1010, y + 900), "Kit T-Rex Box",
               "Te llevamos un equipo reacondicionado con la programación personalizada, listo para el HDMI.",
               PRICES["kit"], "desde", (214, 160, 30))
    finish(c, False)
    save(c, P + "16_sin_computador.png")

    tv_piece(P + "17_canal_con_su_nombre.png", ["El canal de", ("Tomás", CORAL)],
             channel_screen("Tomás", "04"), checks=["Su nombre y su logo", "Sus horarios", "Comerciales con su nombre"],
             pill_text=f"Personalizada {PRICES['personalizada']}", right="CH 04")

    c, y = card_piece(P + "18_vamos_a_tu_casa.png", ["Vamos a", ("tu casa", TEAL)])
    for i, (head, text) in enumerate([("Retiro", "Pasamos a buscar tu computador."),
                                      ("Instalación", "Lo transformamos en tu tele T-Rex."),
                                      ("Entrega", "Lo conectamos a tu tele y te explicamos todo.")]):
        yy = y + 50 + i * 230
        rounded(c, (80, yy, 1000, yy + 190), 30, fill=WHITE, outline=NAVY, width=5, shadow=(0, 8))
        d = ImageDraw.Draw(c)
        d.ellipse((110, yy + 45, 210, yy + 145), fill=(TEAL, CORAL, YELLOW)[i], outline=NAVY, width=5)
        draw_text(c, (160, yy + 95), str(i + 1), font("title", 58), fill=NAVY)
        draw_text(c, (250, yy + 60), head, font("title", 50), fill=NAVY, anchor="lm")
        draw_text(c, (250, yy + 125), text, font("body7", 34), fill=GREY, anchor="lm")
    draw_text(c, (540, y + 760), f"{CITY} · todo en persona", font("title", 46), fill=CORAL)
    finish(c, False)
    save(c, P + "18_vamos_a_tu_casa.png")

    c, y = card_piece(P + "19_ultimos_cupos_navidad.png", ["Últimos cupos", ("para Navidad", CORAL)],
                      left="REC", right="DIC 2026")
    paste(c, shadowed(sprite("trex_navidad", height=560), (10, 12)), 540, y + 30, "mt")
    draw_text(c, (540, y + 660), f"Pedidos hasta el {DEADLINE}", font("title", 60), fill=NAVY)
    pill(c, 540, y + 790, f"Instalación desde {PRICES['instalacion']}", 44, fill=TEAL)
    finish(c, False)
    save(c, P + "19_ultimos_cupos_navidad.png")

    c, y = card_piece(P + "20_precios.png", ["Elige tu", ("plan", CORAL)])
    yy = y + 40
    for name, desc, price, normal, accent, badge in PLANS:
        price_card(c, (50, yy, 1030, yy + 255), name, desc, price, normal, accent, badge, name_size=40,
                   price_size=62, desc_size=27)
        yy += 285
    finish(c, False)
    save(c, P + "20_precios.png")


# ---------------------------------------------------------------- the 20 stories
def stories():
    S = "historias_20/"
    tv_piece(S + "01_te_acuerdas.png", ["¿Te acuerdas", ("de esto?", CORAL)], noise(), story=True,
             text="La tele de antes vuelve. Para tus hijos.", right="CH --")
    tv_piece(S + "02_carta_de_ajuste.png", ["Antes la tele", ("empezaba así", TEAL)],
             test_card(), story=True,
             text="T-Rex Bites trae la carta de ajuste, las cortinillas y el fin de transmisiones.", right="CH 01")
    tv_piece(S + "03_dibujos_de_la_manana.png", ["Dibujos de", ("la mañana", YELLOW)],
             on_screen(cartoon("jack_and_the_beanstalk_1933", 4), "CH 03", "CUENTOS"), story=True,
             text="Se prende y ya hay algo dando. Como cuando éramos niños.", right="CH 03")

    c, y = card_piece(S + "04_pregunta_hora_dormir.png", ["¿A qué hora se", ("duermen tus hijos?", CORAL)], story=True)
    paste(c, shadowed(sprite("trex_durmiendo", height=520), (10, 12)), 540, y + 40, "mt")
    sticker_box(c, y + 640, 420, "Pon aquí el sticker de pregunta")
    finish(c, True)
    save(c, S + "04_pregunta_hora_dormir.png")

    c, y = card_piece(S + "05_encuesta_tele_o_youtube.png", ["¿Tele con horario", ("o videos sin fin?", TEAL)],
                      story=True)
    paste(c, tv_with(on_screen(cartoon("balloon_land_1935"), "CH 02"), 620), 540, y + 30, "mt")
    sticker_box(c, y + 740, 360, "Pon aquí la encuesta")
    finish(c, True)
    save(c, S + "05_encuesta_tele_o_youtube.png")

    c, y = card_piece(S + "06_quiz_cuantos_canales.png", ["¿Cuántos canales", ("trae la instalación?", CORAL)],
                      story=True)
    paste(c, shadowed(sprite("trex_control", height=520), (10, 12)), 540, y + 30, "mt")
    sticker_box(c, y + 620, 380, "Quiz: 1 · 3 (correcta) · 10")
    draw_text(c, (540, y + 1060), "Y puedes crear todos los que quieras", font("body7", 36), fill=GREY)
    finish(c, True)
    save(c, S + "06_quiz_cuantos_canales.png")

    tv_piece(S + "07_manos_limpias.png", ["Antes de comer", ("¡manos limpias!", TEAL)],
             on_screen(frame("manos_limpias", 6), "TANDA"), story=True, left="REC", right="TANDA",
             text="Los comerciales T-Rex enseñan hábitos entre programa y programa.")
    tv_piece(S + "08_dientes_fuertes.png", ["Dientes", ("fuertes", CORAL)],
             on_screen(frame("dientes_fuertes", 8), "TANDA"), story=True, left="REC", right="TANDA",
             text="El T-Rex lo dice una vez. Tú ya no tienes que repetirlo diez.")
    tv_piece(S + "09_fin_de_transmisiones.png", ["20:30", ("Fin de transmisiones", CORAL)],
             pantalla("fin_transmision"), story=True, right="20:30",
             text="A la hora de dormir la tele se despide y se apaga sola.")
    tv_piece(S + "10_se_acabo_por_hoy.png", ["Se acabó", ("por hoy", TEAL)], pantalla("se_acabo"), story=True,
             text="Límite de tele por día: cuando se cumple, la tele avisa.", right="LÍMITE")

    c, y = card_piece(S + "11_control_celular.png", ["Tu celular", ("es el control", TEAL)], story=True)
    paste(c, phone_shot("control_celular", 1050), 540, y + 40, "mt")
    finish(c, True)
    save(c, S + "11_control_celular.png")

    tv_piece(S + "12_mensaje_a_la_tele.png", ["Mensaje", ("a la tele", CORAL)],
             with_message(cartoon("somewhere_in_dreamland_1936_b"), "¡A bañarse!"), story=True,
             text="Lo escribes en el celular y aparece en la pantalla.")

    c, y = card_piece(S + "13_panel_de_los_papas.png", ["El panel de", ("los papás", CORAL)], story=True)
    paste(c, screenshot("panel_tanda", 1000), 540, y + 40, "mt")
    checklist(c, 120, y + 720, ["Sube videos desde el celular", "Arma la semana arrastrando",
                                "Prende o apaga los comerciales", "Hora de dormir y PIN"], 42, gap=1.55,
              max_w=840)
    finish(c, True)
    save(c, S + "13_panel_de_los_papas.png")

    c, y = card_piece(S + "14_que_computador_sirve.png", ["¿Tu computador", ("viejo sirve?", TEAL)], story=True)
    paste(c, shadowed(sprite("trex_guinando", height=420), (10, 12)), 540, y + 30, "mt")
    checklist(c, 120, y + 500, ["64 bits, de 2008 en adelante", "2 GB de RAM (4 ideal)", "Disco de 32 GB o más",
                                "Salida HDMI"], 46, gap=1.55, max_w=840)
    pill(c, 540, y + 1000, f"¿No tienes? Kit desde {PRICES['kit']}", 42, fill=YELLOW, color=NAVY)
    finish(c, True)
    save(c, S + "14_que_computador_sirve.png")

    c, y = card_piece(S + "15_privada_en_tu_casa.png", ["Privada y", ("dentro de tu casa", CORAL)], story=True)
    paste(c, tv_with(on_screen(pantalla("ident")), 640), 540, y + 30, "mt")
    checklist(c, 110, y + 760, ["Funciona en tu casa, sin internet", "Nadie de afuera puede entrar",
                                "Solo desde el WiFi de tu casa, con PIN", "Ustedes deciden y cambian todo"], 46,
              gap=1.55, max_w=880)
    finish(c, True)
    save(c, S + "15_privada_en_tu_casa.png")

    tv_piece(S + "16_canal_de_sofia.png", ["El canal", ("de Sofía", CORAL)], channel_screen("Sofía", "05"),
             story=True, checks=["Con su nombre y su logo", "Sus horarios", "2 comerciales con su nombre"],
             pill_text=f"Personalizada {PRICES['personalizada']}", right="CH 05")

    c, y = card_piece(S + "17_vamos_a_tu_casa.png", ["Todo en persona", ("en Punta Arenas", TEAL)], story=True)
    paste(c, shadowed(sprite("trex_saludando", height=520), (10, 12)), 540, y + 30, "mt")
    checklist(c, 140, y + 620, ["Retiramos tu computador", "Lo transformamos", "Lo conectamos a tu tele",
                                "Te explicamos todo"], 48, gap=1.55, max_w=800)
    finish(c, True)
    save(c, S + "17_vamos_a_tu_casa.png")

    c, y = card_piece(S + "18_precios.png", ["Precios de", ("lanzamiento", CORAL)], story=True)
    yy = y + 50
    for name, desc, price, normal, accent, badge in PLANS:
        price_card(c, (50, yy, 1030, yy + 320), name, desc, price, normal, accent, badge, name_size=46,
                   price_size=70, desc_size=31)
        yy += 360
    finish(c, True)
    save(c, S + "18_precios.png")

    c, y = card_piece(S + "19_cuenta_regresiva.png", ["Pedidos Navidad", (f"hasta el {DEADLINE}", CORAL)],
                      story=True, left="REC", right="DIC 2026")
    paste(c, shadowed(sprite("trex_navidad", height=640), (10, 12)), 540, y + 30, "mt")
    sticker_box(c, y + 760, 300, "Pon aquí la cuenta regresiva")
    finish(c, True)
    save(c, S + "19_cuenta_regresiva.png")

    c, y = card_piece(S + "20_pide_el_tuyo.png", ["Pide el", ("tuyo", CORAL)], story=True)
    paste(c, logo(420), 540, y + 240)
    paste(c, qr(whatsapp_url(), 440), 540, y + 750)
    draw_text(c, (540, y + 1010), "Escanea o toca el link", font("body", 40), fill=NAVY)
    finish(c, True)
    save(c, S + "20_pide_el_tuyo.png")


if __name__ == "__main__":
    posts()
    stories()
    print("listo")

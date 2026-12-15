"""T-Rex Bites' social media pieces: feed posts, a carousel, stories, profile
pictures, covers and the ads for Facebook / WhatsApp groups.

    python3 marketing/redes/make_redes.py      ->  marketing/redes/salida/

Prices, phone and city live in kit.py.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (CITY, CORAL, CREAM, DEADLINE, GEMINI, NAVY, OUT, PHONE, PRICES, ROOT, TEAL,  # noqa: E402
                 WHITE, YELLOW, art, canvas, chat_icon, color_bars, contact, cover, crt, draw_text, fit, font,
                 logo, logo_tele, osd, paragraph, paste, pill, puffy, qr, rounded, save, shadowed, sprite,
                 text_size, tv_with, whatsapp_url, wrap)

COMERCIALES = ROOT / "system" / "media" / "comerciales"
SCRATCH = OUT / ".cuadros"

# the drawn part of each step picture (rows of the 1790x2240 originals)
STEPS = [
    ("paso1_pc_viejo", (760, 1765), "Nos entregas tu PC viejo", "Lo retiramos en tu casa, en Punta Arenas."),
    ("paso2_transformamos", (630, 1800), "Lo transformamos",
     "Canales con horario, comerciales de buenos hábitos y hora de dormir."),
    ("paso3_hdmi", (650, 1820), "Lo instalamos en tu tele", "Vamos a tu casa y lo dejamos conectado por HDMI."),
    ("paso4_control", (640, 1835), "Lo controlas desde tu celular",
     "Tú eliges los horarios, el PIN y la hora de dormir."),
]
STEP_COLORS = [TEAL, CORAL, YELLOW, TEAL]


def frame(name, second):
    """A still of one of T-Rex Bites' commercials."""
    SCRATCH.mkdir(parents=True, exist_ok=True)
    out = SCRATCH / f"{name}_{second}.png"
    if not out.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(second), "-i", str(COMERCIALES / f"{name}.mp4"),
                        "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGBA")


def step_art(i):
    name, (y0, y1), _, _ = STEPS[i]
    im = art(name)
    return im.crop((0, y0, im.width, y1))


def vhs(c, left="PLAY", right="CH 03", y=34, size=46):
    osd(c, (44, y), left, size, NAVY, glow=False, icon="play")
    osd(c, (c.width - 44, y), right, size, NAVY, anchor="rt", glow=False)


def check(c, x, y, size=46, color=TEAL):
    d = ImageDraw.Draw(c)
    d.ellipse((x, y, x + size, y + size), fill=color, outline=NAVY, width=3)
    d.line([(x + size * 0.27, y + size * 0.52), (x + size * 0.45, y + size * 0.70), (x + size * 0.75, y + size * 0.32)],
           fill=CREAM, width=max(4, size // 9), joint="curve")


def checklist(c, x, y, items, size=40, gap=1.55, max_w=820, color=TEAL):
    f = font("body", size)
    for item in items:
        check(c, x, y + 2, round(size * 1.1), color)
        lines = wrap(item, f, max_w)
        for k, ln in enumerate(lines):
            draw_text(c, (x + size * 1.5, y + k * size * 1.18), ln, f, fill=NAVY, anchor="lt")
        y += round(size * gap + (len(lines) - 1) * size * 1.18)
    return y


def dots(c, y, n, current):
    d = ImageDraw.Draw(c)
    cx = c.width // 2 - (n - 1) * 17
    for i in range(n):
        r = 9 if i == current else 6
        d.ellipse((cx + i * 34 - r, y - r, cx + i * 34 + r, y + r), fill=NAVY if i == current else (200, 190, 170))


def channel_screen(name="Martina", number="07"):
    """The screen of a personalized channel: the kid's name with the T-Rex."""
    s = canvas(1280, 1100, TEAL)
    d = ImageDraw.Draw(s)
    for k in range(18):  # sun rays, like the brand's screens
        import math
        a0, a1 = k * 20, k * 20 + 10
        r = 1400
        cx, cy = 640, 560
        d.polygon([(cx, cy), (cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))),
                   (cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)))], fill=(30, 175, 150))
    paste(s, shadowed(sprite("trex_saludando", height=560), (8, 10)), 640, 520)
    puffy(s, 640, 780, [("Canal de " + name, YELLOW)], 120, max_w=1150)
    osd(s, (60, 50), f"CH {number}", 90, WHITE)
    return s


def price_card(c, box, name, desc, price, normal=None, accent=TEAL, badge=None, name_size=44, price_size=68,
               desc_size=29):
    x0, y0, x1, y1 = box
    rounded(c, box, 34, fill=WHITE, outline=NAVY, width=5, shadow=(0, 10))
    ImageDraw.Draw(c).rounded_rectangle((x0 + 5, y0 + 5, x0 + 26, y1 - 5), 14, fill=accent)
    right = x1 - 40
    draw_text(c, (right, (y0 + y1) // 2 - (14 if normal and normal != "desde" else -10 if normal else 0)), price, font("title", price_size), fill=accent,
              anchor="rm", stroke=3, stroke_fill=NAVY)
    if normal == "desde":
        draw_text(c, (right, y0 + 40), "desde", font("body", 28), fill=(60, 70, 95), anchor="rt")
    elif normal:
        f = font("body7", 26)
        t = f"Normal {normal}"
        w, h = text_size(t, f)
        yy = (y0 + y1) // 2 + price_size // 2 + 8
        draw_text(c, (right, yy), t, f, fill=(120, 120, 130), anchor="rm")
        ImageDraw.Draw(c).line([(right - w, yy), (right, yy)], fill=(120, 120, 130), width=3)
    pw = text_size(price, font("title", price_size))[0]
    text_w = (right - pw - 30) - (x0 + 56)
    y = y0 + 30
    for ln in wrap(name, font("title", name_size), text_w):
        draw_text(c, (x0 + 56, y), ln, font("title", name_size), fill=NAVY, anchor="lt")
        y += round(name_size * 1.08)
    paragraph(c, x0 + 56, y + 6, desc, desc_size, text_w, kind="body7", line=1.2, align="left",
              fill=(60, 70, 95))
    if badge:
        pill(c, x1 - 150, y0, badge, 28, fill=CORAL, color=CREAM, pad=(22, 10), shadow=False)


PLANS = [
    ("Instalación T-Rex", "En tu PC viejo: 3 canales, comerciales T-Rex, hora de dormir y control desde el celular.",
     PRICES["instalacion"], PRICES["instalacion_normal"], TEAL, None),
    ("Programación personalizada", "Canal con el nombre de tu hijo, grilla armada con ustedes y 2 comerciales con su nombre.",
     PRICES["personalizada"], PRICES["personalizada_normal"], CORAL, "La favorita"),
    ("Kit T-Rex Box", "¿No tienes computador? Incluye el equipo listo para enchufar.",
     PRICES["kit"], "desde", (214, 160, 30), None),
]


# ---------------------------------------------------------------- feed (1080x1350)
def feed_navidad():
    c = canvas(1080, 1350)
    paste(c, cover(art("navidad_arbol_tele"), 1080, 1350), 540, 740)
    puffy(c, 540, 40, ["Esta Navidad, regálale", ("la tele de antes", CORAL)], 84, max_w=1010)
    pill(c, 540, 1170, f"Instalación desde {PRICES['instalacion']}", 46, fill=TEAL)
    draw_text(c, (540, 1262), f"{CITY} · Pedidos hasta el {DEADLINE}", font("body", 32), fill=NAVY)
    save(c, "feed/01_navidad_regala.png")


def feed_cinta():
    c = cover(art("navidad_regala_cinta"), 1080, 1350)
    draw_text(c, (540, 1186), f"Desde {PRICES['instalacion']} · {CITY}", font("title", 50), fill=NAVY)
    save(c, "feed/02_regala_cinta.png")


def carousel():
    n = 6
    # 1: cover
    c = canvas(1080, 1350)
    vhs(c, "PLAY", "1/6")
    y = puffy(c, 540, 100, ["¿Cómo funciona", ("T-Rex Bites?", CORAL)], 92, max_w=980)
    paste(c, tv_with(frame("manos_limpias", 4), 640), 540, y + 330)
    paragraph(c, 540, 1010, "Tu computador viejo convertido en la tele de antes. En 4 pasos, todo en Punta Arenas.",
              40, 900)
    pill(c, 540, 1215, "Desliza  »", 42, fill=YELLOW, color=NAVY)
    dots(c, 1310, n, 0)
    save(c, "feed/03_carrusel_1_portada.png")
    for i, (_, _, title, sub) in enumerate(STEPS):
        c = canvas(1080, 1350)
        vhs(c, f"PASO {i + 1}", f"{i + 2}/6")
        pill(c, 540, 130, f"Paso {i + 1}", 40, fill=STEP_COLORS[i], color=NAVY if STEP_COLORS[i] == YELLOW else CREAM)
        y = puffy(c, 540, 200, [(title, STEP_COLORS[i])], 74, max_w=1000)
        im = fit(step_art(i), 1000, 1110 - y - 40)
        paste(c, im, 540, (y + 1110) // 2 + 10)
        paragraph(c, 540, 1135, sub, 42, 900)
        dots(c, 1310, n, i + 1)
        save(c, f"feed/03_carrusel_{i + 2}_paso{i + 1}.png")
    c = canvas(1080, 1350)
    vhs(c, "REC", "6/6")
    puffy(c, 540, 90, ["Pedidos hasta el", (DEADLINE, CORAL)], 86, max_w=1000)
    paste(c, shadowed(sprite("trex_navidad", height=520), (10, 12)), 330, 660)
    paste(c, qr(whatsapp_url(), 330), 760, 640)
    draw_text(c, (760, 830), "Escanea y escríbenos", font("body", 28), fill=NAVY)
    pill(c, 540, 1010, f"Instalación desde {PRICES['instalacion']}", 46, fill=TEAL)
    draw_text(c, (540, 1110), f"Cupos limitados · {CITY}", font("body", 36), fill=NAVY)
    contact(c, 540, 1200, 40)
    dots(c, 1310, n, 5)
    save(c, "feed/03_carrusel_6_pedidos.png")


def feed_precios():
    c = canvas(1080, 1350)
    vhs(c, "PLAY", "CH 03")
    puffy(c, 540, 90, ["Precios de lanzamiento"], 76, max_w=1000)
    draw_text(c, (540, 222), f"Navidad 2026 · {CITY} · a domicilio", font("body", 36), fill=NAVY)
    y = 290
    for name, desc, price, normal, accent, badge in PLANS:
        price_card(c, (50, y, 1030, y + 270), name, desc, price, normal, accent, badge)
        y += 305
    contact(c, 540, 1275, 40)
    save(c, "feed/04_precios.png")


def feed_anti_scroll():
    c = canvas(1080, 1350)
    vhs(c, "PLAY", "CH 03")
    puffy(c, 540, 90, [("Anti-scroll", CORAL)], 120)
    draw_text(c, (540, 262), "La tele de antes, para tus hijos", font("title", 50), fill=NAVY)
    paste(c, tv_with(frame("dientes_fuertes", 5), 520), 540, 330, "mt")
    checklist(c, 120, 960, ["Canales con horario, como antes", "Sin algoritmos, sin anuncios, sin internet",
                            "Comerciales que enseñan buenos hábitos", "A la hora de dormir, se despide sola",
                            "Tú lo controlas desde el celular"], 38, gap=1.5)
    save(c, "feed/05_anti_scroll.png")


def feed_personalizado():
    c = canvas(1080, 1350)
    vhs(c, "PLAY", "CH 07")
    puffy(c, 540, 90, ["Su propio", ("canal de tele", CORAL)], 92)
    paste(c, tv_with(channel_screen(), 560), 540, 330, "mt")
    checklist(c, 130, 1000, ["Con su nombre y su logo", "Sus horarios: comida, baño y dormir",
                            "Comerciales con su nombre"], 40, gap=1.5)
    pill(c, 540, 1265, f"Programación personalizada {PRICES['personalizada']}", 38, fill=CORAL)
    save(c, "feed/06_canal_personalizado.png")


def feed_regala_cuadrado():
    c = art("navidad_regala_cuadrado")
    for cx, price, what, tab in ((525, PRICES["instalacion"], "Instalación", NAVY),
                                 ((1025), PRICES["personalizada"], "Personalizada", CREAM)):
        draw_text(c, (cx, 1680), what, font("title", 40), fill=tab)
        draw_text(c, (cx, 1778), price, font("title", 100), fill=NAVY)
    paste(c, qr(whatsapp_url(), 250), 1547, 1757)
    c = c.resize((1080, 1080), Image.LANCZOS)
    save(c, "feed/07_regala_cuadrado.png")


def feed_flyer_kits():
    c = art("navidad_flyer_kits")
    for (y0, y1), label, price in (((1834, 1982), "Instalación en tu PC", PRICES["instalacion"]),
                                   ((2045, 2195), "Con programación personalizada", PRICES["personalizada"])):
        cy = (y0 + y1) // 2 + 12
        f = font("body", 38)
        draw_text(c, (205, cy), label, f, fill=NAVY, anchor="lm")
        draw_text(c, (1025, cy), price, font("title", 64), fill=CORAL, anchor="rm")
    paste(c, qr(whatsapp_url(), 252), 1354, 2005)
    save(c, "feed/08_flyer_kits.png")


# ---------------------------------------------------------------- stories (1080x1920)
def story_navidad():
    c = canvas(1080, 1920)
    a = cover(art("navidad_arbol_tele"), 1080, 1350)
    paste(c, a, 540, 1010)
    puffy(c, 540, 150, ["Esta Navidad,", ("regálale la tele", CORAL), ("de antes", CORAL)], 100, max_w=1000)
    pill(c, 540, 1690, f"Instalación desde {PRICES['instalacion']}", 50, fill=TEAL)
    draw_text(c, (540, 1790), f"{CITY} · a domicilio", font("body", 38), fill=NAVY)
    save(c, "historias/01_navidad.png")


def story_precios():
    c = canvas(1080, 1920)
    vhs(c, "PLAY", "CH 03", y=150)
    puffy(c, 540, 250, ["Precios de", "lanzamiento"], 100)
    draw_text(c, (540, 520), f"Navidad 2026 · {CITY}", font("body", 42), fill=NAVY)
    y = 600
    for name, desc, price, normal, accent, badge in PLANS:
        price_card(c, (50, y, 1030, y + 320), name, desc, price, normal, accent, badge, name_size=46,
                   price_size=70, desc_size=31)
        y += 360
    contact(c, 540, 1720, 42)
    save(c, "historias/02_precios.png")


def story_pedidos():
    c = canvas(1080, 1920)
    osd(c, (70, 170), "REC", 64, NAVY, glow=False, icon="rec")
    osd(c, (1010, 170), "DIC 2026", 64, NAVY, anchor="rt", glow=False)
    puffy(c, 540, 290, ["Pedidos hasta el", (DEADLINE, CORAL)], 100, max_w=1000)
    paste(c, shadowed(sprite("trex_navidad", height=760), (12, 14)), 540, 1030)
    draw_text(c, (540, 1480), f"Cupos limitados · {CITY}", font("body", 48), fill=NAVY)
    pill(c, 540, 1610, "Reserva el tuyo por WhatsApp", 46, fill=TEAL)
    draw_text(c, (540, 1720), PHONE, font("title", 54), fill=NAVY)
    save(c, "historias/03_pedidos_20.png")


def story_como_funciona():
    c = canvas(1080, 1920)
    puffy(c, 540, 180, ["¿Cómo funciona?"], 96)
    y = 400
    for i, (_, _, title, sub) in enumerate(STEPS):
        box = (50, y, 1030, y + 290)
        rounded(c, box, 34, fill=WHITE, outline=NAVY, width=5, shadow=(0, 10))
        thumb = fit(step_art(i), 330, 250)
        paste(c, thumb, 230, y + 145)
        d = ImageDraw.Draw(c)
        d.ellipse((60, y + 14, 130, y + 84), fill=STEP_COLORS[i], outline=NAVY, width=4)
        draw_text(c, (95, y + 49), str(i + 1), font("title", 44), fill=NAVY)
        ty = y + 50
        for ln in wrap(title, font("title", 44), 560):
            draw_text(c, (430, ty), ln, font("title", 44), fill=NAVY, anchor="lt")
            ty += 50
        paragraph(c, 430, ty + 8, sub, 30, 560, kind="body7", align="left", fill=(60, 70, 95))
        y += 325
    contact(c, 540, 1760, 42)
    save(c, "historias/04_como_funciona.png")


def story_personalizado():
    c = canvas(1080, 1920)
    vhs(c, "PLAY", "CH 07", y=150)
    puffy(c, 540, 250, ["Su propio", ("canal de tele", CORAL)], 104)
    paste(c, tv_with(channel_screen(), 680), 540, 520, "mt")
    checklist(c, 130, 1330, ["Con su nombre y su logo", "Sus horarios: comida, baño y dormir",
                             "Comerciales con su nombre"], 44, gap=1.5)
    pill(c, 540, 1720, f"Personalizada {PRICES['personalizada']}", 48, fill=CORAL)
    save(c, "historias/05_personalizado.png")


def story_encuesta():
    c = canvas(1080, 1920)
    vhs(c, "PLAY", "CH 03", y=150)
    puffy(c, 540, 260, ["¿Tu hijo ve tele", ("o scrollea?", CORAL)], 96, max_w=1000)
    paste(c, tv_with(frame("mover_la_cola", 6), 640), 540, 500, "mt")
    draw_text(c, (540, 1270), "Cuéntanos aquí abajo", font("body", 44), fill=NAVY)
    # the space 1290-1700 stays empty for Instagram's poll sticker
    color_bars(c, (0, 1880, 1080, 1890))
    save(c, "historias/06_encuesta.png")


def story_contacto():
    c = canvas(1080, 1920)
    paste(c, logo(560), 540, 520)
    draw_text(c, (540, 880), "La tele de antes, para tus hijos", font("title", 52), fill=NAVY)
    paste(c, qr(whatsapp_url(), 470), 540, 1230)
    draw_text(c, (540, 1500), "Escanea y escríbenos", font("body", 40), fill=NAVY)
    contact(c, 540, 1600, 50)
    draw_text(c, (540, 1700), f"{CITY} · retiro e instalación a domicilio", font("body", 34), fill=NAVY)
    save(c, "historias/07_contacto.png")


def gift_card(w):
    """The 'Vale por una tele' card."""
    h = round(w * 0.6)
    card = Image.new("RGBA", (w + 20, h + 24), (0, 0, 0, 0))
    rounded(card, (0, 0, w, h), 40, fill=WHITE, outline=NAVY, width=6, shadow=(14, 18))
    color_bars(card, (6, 40, w - 6, 56))
    puffy(card, w // 2, 90, ["VALE POR UNA TELE", ("T-REX BITES", CORAL)], 64, max_w=w - 260)
    paste(card, logo_tele(200), w - 130, h - 150)
    f = font("body", 40)
    draw_text(card, (60, h - 150), "Para:", f, fill=NAVY, anchor="lm")
    ImageDraw.Draw(card).line([(180, h - 125), (w - 280, h - 125)], fill=NAVY, width=4)
    draw_text(card, (60, h - 70), "Instalación T-Rex Bites", font("body7", 32), fill=(60, 70, 95), anchor="lm")
    return card


def story_vale():
    c = canvas(1080, 1920)
    puffy(c, 540, 200, ["¿No alcanzas", ("antes de Navidad?", CORAL)], 92, max_w=1000)
    paste(c, gift_card(920), 545, 900)
    paragraph(c, 540, 1300, "Regala el vale: lo pones bajo el árbol y lo instalamos en enero.", 48, 900)
    pill(c, 540, 1640, "Pídelo por WhatsApp", 48, fill=TEAL)
    draw_text(c, (540, 1750), PHONE, font("title", 54), fill=NAVY)
    save(c, "historias/08_vale_regalo.png")
    card = gift_card(1600)
    bg = canvas(card.width + 80, card.height + 80)
    paste(bg, card, bg.width // 2, bg.height // 2)
    save(bg, "imprimir/vale_regalo.png")


# ---------------------------------------------------------------- profiles and covers
def profiles():
    im = art("logo_tele_verde").resize((1080, 1080), Image.LANCZOS)
    save(im, "perfil/foto_perfil.png")
    nav = art("destacada_navidad")
    cx, cy, r = 725, 1288, 640
    navc = nav.crop((cx - r, cy - r, cx + r, cy + r)).resize((1080, 1080), Image.LANCZOS)
    save(navc, "perfil/foto_perfil_navidad.png")
    for name in ("destacada_que_es", "destacada_precios", "destacada_navidad", "destacada_clientes"):
        save(art(name).resize((1080, 1920), Image.LANCZOS), f"perfil/destacadas/{name.split('_', 1)[1]}.png")
    # a fifth highlight in the same style: "Cómo funciona" (the T-Rex with the remote)
    c = Image.open(GEMINI / "destacada_clientes.jpg").convert("RGBA").resize((1080, 1920), Image.LANCZOS)
    d = ImageDraw.Draw(c)
    d.ellipse((540 - 455, 960 - 455, 540 + 455, 960 + 455), fill=CREAM)
    d.ellipse((540 - 420, 960 - 420, 540 + 420, 960 + 420), fill=YELLOW, outline=NAVY, width=12)
    paste(c, sprite("trex_control", height=640), 540, 975)
    save(c, "perfil/destacadas/como_funciona.png")


def banner(base, w, h, focus, text_x, text_y, title_size, tag_size, name):
    c = cover(base, w, h, focus)
    lt = logo_tele(round(h * 0.42))
    paste(c, lt, text_x, text_y, "mb")
    y = puffy(c, text_x, text_y + 10, [("T-REX BITES", TEAL)], title_size)
    draw_text(c, (text_x, y + 4), "La tele de antes, para tus hijos", font("title", tag_size), fill=NAVY, anchor="mt")
    draw_text(c, (text_x, y + tag_size + 22), f"{CITY} · {PHONE}", font("body", round(tag_size * 0.8)), fill=NAVY,
              anchor="mt")
    save(c, name)


def covers():
    banner(art("living_banner"), 1640, 624, (0.5, 0.5), 360, 290, 64, 30, "perfil/portada_facebook.png")
    banner(art("navidad_banner"), 1640, 624, (0.5, 0.5), 360, 290, 64, 30, "perfil/portada_facebook_navidad.png")
    banner(art("living_banner"), 1500, 500, (0.5, 0.5), 330, 225, 52, 26, "perfil/portada_x.png")
    banner(art("living_16x9"), 2560, 1440, (0.5, 0.5), 930, 700, 110, 54, "perfil/banner_youtube.png")
    # WhatsApp Business / LinkedIn style wide cover
    banner(art("living_16x9"), 1920, 1080, (0.5, 0.5), 760, 520, 90, 44, "perfil/portada_16x9.png")


# ---------------------------------------------------------------- Facebook / WhatsApp groups
def group_ad():
    c = canvas(1080, 1350)
    d = ImageDraw.Draw(c)
    d.rectangle((0, 0, 1080, 120), fill=NAVY)
    paste(c, logo_tele(96), 70, 60, "lm")
    draw_text(c, (180, 60), "T-REX BITES", font("title", 54), fill=YELLOW, anchor="lm")
    osd(c, (1030, 60), f"{CITY.upper()}", 44, CREAM, anchor="rm", glow=False)
    color_bars(c, (0, 120, 1080, 130))
    puffy(c, 540, 160, ["La tele de antes,", ("para tus hijos", CORAL)], 76)
    paragraph(c, 540, 380, "Transformamos tu computador viejo en una tele con varios canales para niños. Privada y en tu casa.",
              36, 940)
    paste(c, tv_with(frame("combustible_dinosaurio", 5), 420), 250, 690)
    checklist(c, 480, 520, ["Canales con horario", "Comerciales de buenos hábitos", "Se apaga a la hora de dormir",
                            "Control desde tu celular", "Sin internet ni cuentas"], 32, gap=1.45, max_w=520)
    y = 930
    for i, (name, _, price, _, accent, _) in enumerate(PLANS):  # noqa: B007
        x0 = 40 + i * 340
        rounded(c, (x0, y, x0 + 320, y + 190), 28, fill=WHITE, outline=NAVY, width=4, shadow=(0, 8))
        for k, ln in enumerate(wrap(name, font("title", 30), 280)):
            draw_text(c, (x0 + 160, y + 40 + k * 34), ln, font("title", 30), fill=NAVY)
        draw_text(c, (x0 + 160, y + 145), price, font("title", 52), fill=accent,
                  stroke=2, stroke_fill=NAVY)
        if name.startswith("Kit"):
            draw_text(c, (x0 + 160, y + 106), "desde", font("body7", 24), fill=(60, 70, 95))
    draw_text(c, (540, 1165), "Retiro e instalación a domicilio · Pedidos Navidad hasta el 20/12", font("body", 30),
              fill=NAVY)
    contact(c, 440, 1255, 44)
    paste(c, qr(whatsapp_url(), 150), 985, 1250)
    save(c, "grupos/aviso_facebook.png")


def group_square():
    c = canvas(1080, 1080)
    vhs(c, "PLAY", "CH 03")
    puffy(c, 540, 90, ["La tele de antes,", ("para tus hijos", CORAL)], 76)
    paste(c, tv_with(frame("manos_limpias", 4), 440), 290, 560)
    checklist(c, 540, 380, ["En tu PC viejo", "Canales con horario", "Hora de dormir", "Control desde el celular"],
              34, gap=1.5, max_w=480)
    pill(c, 760, 760, f"Desde {PRICES['instalacion']}", 44, fill=TEAL)
    draw_text(c, (540, 905), f"{CITY} · a domicilio", font("body", 36), fill=NAVY)
    contact(c, 540, 990, 44)
    save(c, "grupos/aviso_whatsapp.png")


def main():
    for f in (feed_navidad, feed_cinta, carousel, feed_precios, feed_anti_scroll, feed_personalizado,
              feed_regala_cuadrado, feed_flyer_kits, story_navidad, story_precios, story_pedidos,
              story_como_funciona, story_personalizado, story_encuesta, story_contacto, story_vale, profiles,
              covers, group_ad, group_square):
        f()
        print("ok", f.__name__)


if __name__ == "__main__":
    main()

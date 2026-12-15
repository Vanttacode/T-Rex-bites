#!/usr/bin/env python3
"""Reference pictures for Gemini and for social media: T-Rex Bites on a TV, its screens, its commercials and its character.

    python3 marketing/make_referencias.py     writes marketing/referencias/*.png
(the panel and remote screenshots are taken from the running panel, see README)
"""
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "marketing" / "referencias"
MEDIA = ROOT / "system" / "media"
ADS = MEDIA / "comerciales"
SPRITES = ROOT / "branding" / "comerciales"
FONT = ROOT / "panel" / "static" / "fonts" / "fredoka-latin-700-normal.woff2"
NAVY, CREAM, TEAL, YELLOW, PINK = (30, 51, 84), (255, 248, 232), (18, 162, 139), (247, 199, 74), (232, 69, 107)


def frame_of(video, seconds):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "f.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(seconds), "-i", str(video), "-frames:v", "1", str(out)],
                       check=True)
        return Image.open(out).convert("RGB")


def on_tv(picture):
    """The illustrated TV of the "A continuación" screen, showing picture."""
    box = json.loads((MEDIA / "a_continuacion.json").read_text())
    room = Image.open(MEDIA / "a_continuacion_marco.png").convert("RGBA")
    canvas = Image.new("RGBA", room.size, NAVY + (255,))
    pic = picture.convert("RGBA")
    # fill the screen (cover), it sits under the frame's transparent screen
    s = max(box["w"] / pic.width, box["h"] / pic.height) * 1.08
    pic = pic.resize((round(pic.width * s), round(pic.height * s)), Image.LANCZOS)
    canvas.alpha_composite(pic, (box["x"] + box["w"] // 2 - pic.width // 2, box["y"] + box["h"] // 2 - pic.height // 2))
    canvas.alpha_composite(room)
    return canvas.convert("RGB")


def titled_sheet(items, cols, title, cell=(640, 360)):
    """A labelled grid of pictures."""
    font = ImageFont.truetype(str(FONT), 30)
    big = ImageFont.truetype(str(FONT), 52)
    rows = (len(items) + cols - 1) // cols
    pad, label_h, head = 24, 46, 110
    W = cols * cell[0] + (cols + 1) * pad
    H = head + rows * (cell[1] + label_h + pad) + pad
    sheet = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 28), title, font=big, fill=NAVY)
    for i, (label, im) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (cell[0] + pad)
        y = head + r * (cell[1] + label_h + pad)
        im = im.convert("RGBA")
        im.thumbnail(cell, Image.LANCZOS)
        bgc = Image.new("RGBA", cell, (255, 255, 255, 255))
        bgc.alpha_composite(im, ((cell[0] - im.width) // 2, (cell[1] - im.height) // 2))
        sheet.paste(bgc.convert("RGB"), (x, y))
        d.rectangle([x - 2, y - 2, x + cell[0] + 1, y + cell[1] + 1], outline=NAVY, width=3)
        d.text((x, y + cell[1] + 8), label, font=font, fill=NAVY)
    return sheet


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ads = [("Manos limpias", "manos_limpias", 5), ("Dientes fuertes", "dientes_fuertes", 9),
           ("Combustible de dinosaurio", "combustible_dinosaurio", 4.5), ("A mover la cola", "mover_la_cola", 7)]
    frames = {key: frame_of(ADS / f"{key}.mp4", t) for _, key, t in ads}

    # the illustrated TV, showing T-Rex Bites
    on_tv(Image.open(MEDIA / "ident.png")).save(OUT / "en_la_tele_carta_de_ajuste.png")
    for _, key, _ in ads:
        on_tv(frames[key]).save(OUT / f"en_la_tele_{key}.png")

    # the channel's own screens
    screens = [("Carta de ajuste (entre programas)", "ident.png"), ("Ya volvemos (abre la tanda)", "ya_volvemos.png"),
               ("A continuación (cierra la tanda)", "a_continuacion.png"),
               ("Fin de transmisiones", "fin_transmision.png"), ("Hora de dormir", "a_dormir.png"),
               ("Bienvenida", "bienvenida.png")]
    titled_sheet([(l, Image.open(MEDIA / f)) for l, f in screens], 3,
                 "T-Rex Bites: pantallas del canal").save(OUT / "pantallas_del_canal.png")

    # commercials
    titled_sheet([(l, frames[k]) for l, k, _ in ads], 2,
                 "T-Rex Bites: comerciales de buenos hábitos").save(OUT / "comerciales.png")

    # the character
    poses = [("Sucio", "01_manos/sprites/pose_sucio.png"), ("Lavándose", "01_manos/sprites/pose_lavando.png"),
             ("Cepillándose", "02_dientes/sprites/pose_cepillando.png"), ("Sonrisa", "02_dientes/sprites/pose_sonrisa.png"),
             ("Comiendo sano", "03_comida/sprites/pose_comiendo.png"), ("Con energía", "03_comida/sprites/pose_energia.png"),
             ("Bailando", "04_actividad/sprites/pose_baile.png"), ("Celebrando", "04_actividad/sprites/pose_celebracion.png")]
    titled_sheet([(l, Image.open(SPRITES / p)) for l, p in poses], 4, "T-Rex Bites: el personaje",
                 cell=(420, 420)).save(OUT / "personaje.png")

    # logos
    for name in ("logo-vertical.png", "logo-tele.png"):
        Image.open(ROOT / "panel" / "static" / "brand" / name).save(OUT / name)
    print(OUT)


if __name__ == "__main__":
    main()

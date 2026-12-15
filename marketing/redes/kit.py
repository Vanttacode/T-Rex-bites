"""Shared drawing kit for T-Rex Bites' social media pieces.

The brand look: cream background, navy outlines, puffy Fredoka letters in
teal / yellow / coral, and the T-Rex illustrations. The 80s/90s touch stays
small: a VHS on-screen label, a thin strip of color bars, scanlines inside TV
screens.
"""
import json
from pathlib import Path

import numpy as np
import qrcode
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
GEMINI = HERE / "gemini"
SPRITES = HERE / "sprites"
OUT = HERE / "salida"
FONTS = ROOT / "panel" / "static" / "fonts"

NAVY = (30, 51, 84)
TEAL = (18, 162, 139)
YELLOW = (247, 199, 74)
CORAL = (232, 69, 107)
CREAM = (255, 248, 232)
WHITE = (255, 255, 255)
GREEN = (120, 190, 90)

PHONE = "+56 9 3776 6334"
WHATSAPP = "https://wa.me/56937766334"
WA_TEXT = "Hola! Quiero saber más de T-Rex Bites 🦖📺"
CITY = "Punta Arenas"
PRICES = {"instalacion": "$29.990", "instalacion_normal": "$39.990",
          "personalizada": "$79.990", "personalizada_normal": "$99.990",
          "kit": "$149.990", "comercial": "$9.990"}
DEADLINE = "20 de diciembre"

_FONT_FILES = {
    "title": FONTS / "fredoka-latin-700-normal.woff2",
    "title6": FONTS / "fredoka-latin-600-normal.woff2",
    "body": FONTS / "nunito-latin-800-normal.woff2",
    "body7": FONTS / "nunito-latin-700-normal.woff2",
    "vcr": HERE / "fonts" / "VT323-Regular.ttf",
    "pixel": HERE / "fonts" / "PressStart2P-Regular.ttf",
}
_cache = {}


def font(kind, size):
    key = (kind, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(str(_FONT_FILES[kind]), size)
    return _cache[key]


def canvas(w, h, color=CREAM):
    return Image.new("RGBA", (w, h), color + (255,))


def art(name):
    return Image.open(GEMINI / f"{name}.jpg").convert("RGBA")


def sprite(name, height=None, width=None):
    im = Image.open(SPRITES / f"{name}.png").convert("RGBA")
    if height:
        im = im.resize((round(im.width * height / im.height), height), Image.LANCZOS)
    elif width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    return im


def logo(height):
    im = Image.open(ROOT / "marketing" / "referencias" / "logo-vertical.png").convert("RGBA")
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def logo_tele(height):
    im = Image.open(ROOT / "marketing" / "referencias" / "logo-tele.png").convert("RGBA")
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def fit(im, w, h):
    """Scale to fit inside w x h."""
    s = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def cover(im, w, h, focus=(0.5, 0.5)):
    """Scale and crop to fill w x h."""
    s = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
    x = round((im.width - w) * focus[0])
    y = round((im.height - h) * focus[1])
    return im.crop((x, y, x + w, y + h))


def paste(base, im, x, y, anchor="mm"):
    """Paste with anchor: first letter l/m/r, second t/m/b."""
    if anchor[0] == "m":
        x -= im.width // 2
    elif anchor[0] == "r":
        x -= im.width
    if anchor[1] == "m":
        y -= im.height // 2
    elif anchor[1] == "b":
        y -= im.height
    base.alpha_composite(im, (round(x), round(y)))
    return (round(x), round(y), round(x) + im.width, round(y) + im.height)


def shadowed(im, offset=(10, 12), color=NAVY, alpha=255):
    """A hard offset shadow under a sticker (a little 90s)."""
    a = im.getchannel("A")
    out = Image.new("RGBA", (im.width + abs(offset[0]), im.height + abs(offset[1])), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, color + (0,))
    sh.putalpha(a.point(lambda v: v * alpha // 255))
    out.alpha_composite(sh, (max(0, offset[0]), max(0, offset[1])))
    out.alpha_composite(im, (max(0, -offset[0]), max(0, -offset[1])))
    return out


# ---------- text ----------
def text_size(text, f, stroke=0):
    box = f.getbbox(text, stroke_width=stroke)
    return box[2] - box[0], box[3] - box[1]


def draw_text(base, xy, text, f, fill=NAVY, anchor="mm", stroke=0, stroke_fill=NAVY,
              shadow=None, spacing=0):
    d = ImageDraw.Draw(base)
    if shadow:
        dx, dy, color = shadow
        d.text((xy[0] + dx, xy[1] + dy), text, font=f, fill=color, anchor=anchor,
               stroke_width=stroke, stroke_fill=color)
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


def puffy(base, cx, y, words, size, max_w=None, colors=(TEAL, YELLOW, CORAL), anchor="mt",
          line_gap=0.06):
    """The brand's puffy title: each line a color, navy outline and a hard navy shadow.
    words: list of lines; each line a str or (str, color). Returns the bottom y."""
    lines = []
    for i, line in enumerate(words):
        text, color = (line, colors[i % len(colors)]) if isinstance(line, str) else line
        lines.append((text, color))
    s = size
    if max_w:
        while s > 20 and max(text_size(t, font("title", s), stroke=max(4, s // 12))[0] for t, _ in lines) > max_w:
            s -= 2
    f = font("title", s)
    stroke = max(4, s // 11)
    shadow = max(4, s // 12)
    for text, color in lines:
        draw_text(base, (cx, y), text, f, fill=color, anchor="mt", stroke=stroke, stroke_fill=NAVY,
                  shadow=(0, shadow, NAVY))
        _, h = text_size(text, f, stroke)
        y += round(s * (1 + line_gap)) + shadow
    return y


def wrap(text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if text_size(test, f)[0] <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def paragraph(base, cx, y, text, size, max_w, fill=NAVY, kind="body", line=1.22, align="center"):
    f = font(kind, size)
    for raw in text.split("\n"):
        for ln in wrap(raw, f, max_w):
            if align == "center":
                draw_text(base, (cx, y), ln, f, fill=fill, anchor="mt")
            else:
                draw_text(base, (cx, y), ln, f, fill=fill, anchor="lt")
            y += round(size * line)
    return y


# ---------- shapes ----------
def rounded(base, box, radius, fill=None, outline=None, width=0, shadow=None):
    d = ImageDraw.Draw(base)
    if shadow:
        dx, dy = shadow
        d.rounded_rectangle((box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy), radius, fill=NAVY)
    d.rounded_rectangle(box, radius, fill=fill, outline=outline, width=width)


def pill(base, cx, cy, text, size, fill=TEAL, color=CREAM, pad=(44, 22), kind="title", shadow=True,
         outline=NAVY):
    f = font(kind, size)
    w, h = text_size(text, f)
    box = (cx - w // 2 - pad[0], cy - h // 2 - pad[1], cx + w // 2 + pad[0], cy + h // 2 + pad[1])
    rounded(base, box, (box[3] - box[1]) // 2, fill=fill, outline=outline, width=5 if outline else 0,
            shadow=(0, 9) if shadow else None)
    draw_text(base, (cx, cy), text, f, fill=color, anchor="mm")
    return box


def color_bars(base, box, gap=0):
    """A thin strip of TV test-card bars."""
    colors = [(235, 235, 235), YELLOW, (90, 200, 220), (110, 190, 90), (200, 90, 200), CORAL, (60, 90, 200)]
    x0, y0, x1, y1 = box
    w = (x1 - x0) / len(colors)
    d = ImageDraw.Draw(base)
    for i, c in enumerate(colors):
        d.rectangle((round(x0 + i * w), y0, round(x0 + (i + 1) * w) - gap - 1, y1), fill=c)


def osd(base, xy, text, size=44, color=WHITE, anchor="lt", glow=True, icon=None):
    """VHS on-screen text (PLAY, REC, the date), with a soft glow and a navy edge.
    icon: "play" (a triangle) or "rec" (a red dot) before the text (left anchors only)."""
    f = font("vcr", size)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    if icon:
        top = y + size * 0.22 if anchor[1] == "t" else y - size * 0.30
        h = size * 0.56
        for dx, fill in ((3, NAVY + (200,)), (0, (color if icon == "play" else CORAL) + (255,))):
            if icon == "play":
                d.polygon([(x + dx, top + dx), (x + dx, top + h + dx), (x + h * 0.9 + dx, top + h / 2 + dx)], fill=fill)
            else:
                d.ellipse((x + dx, top + dx, x + h + dx, top + h + dx), fill=fill)
        x += h * 0.9 + size * 0.3
    if glow:
        d.text((x + 3, y + 3), text, font=f, fill=NAVY + (200,), anchor=anchor)
    d.text((x, y), text, font=f, fill=color + (255,), anchor=anchor)
    if glow:
        g = layer.filter(ImageFilter.GaussianBlur(4))
        base.alpha_composite(g)
    base.alpha_composite(layer)


def scanlines(im, strength=0.10, every=4):
    """Soft CRT lines (for screens only)."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    rows = (np.arange(a.shape[0]) % every) < every // 2
    a[rows, :, :3] *= 1 - strength
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def crt(im, radius=40):
    """A screen: scanlines, a soft vignette and rounded corners."""
    im = scanlines(im)
    w, h = im.size
    yy, xx = np.mgrid[0:h, 0:w]
    v = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    shade = 1 - 0.22 * np.clip(v - 0.35, 0, 1)
    a = np.asarray(im).astype(np.float32)
    a[..., :3] *= shade[..., None]
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    return im


def qr(data, size, fg=NAVY, bg=CREAM):
    q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10)
    q.add_data(data)
    q.make(fit=True)
    im = q.make_image(fill_color=fg, back_color=bg).convert("RGBA")
    return im.resize((size, size), Image.NEAREST)


def whatsapp_url(text=WA_TEXT):
    from urllib.parse import quote
    return f"{WHATSAPP}?text={quote(text)}"


def chat_icon(size, color=CREAM, bg=(37, 211, 102)):
    """A round chat-bubble icon (generic, not WhatsApp's logo)."""
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, s - 1, s - 1), fill=bg)
    m = s * 0.24
    d.rounded_rectangle((m, m, s - m, s - m * 1.25), s * 0.12, fill=color)
    d.polygon([(s * 0.36, s - m * 1.3), (s * 0.30, s * 0.82), (s * 0.48, s - m * 1.3)], fill=color)
    for i in range(3):
        cx = s * (0.38 + i * 0.12)
        d.ellipse((cx - s * 0.035, s * 0.44 - s * 0.035, cx + s * 0.035, s * 0.44 + s * 0.035), fill=bg)
    return im.resize((size, size), Image.LANCZOS)


def contact(base, cx, cy, size=46, color=NAVY):
    """WhatsApp line: icon + number."""
    f = font("title", size)
    text = f"WhatsApp {PHONE}"
    w, _ = text_size(text, f)
    icon = chat_icon(round(size * 1.35))
    total = icon.width + 18 + w
    x = cx - total // 2
    paste(base, icon, x, cy, "lm")
    draw_text(base, (x + icon.width + 18, cy), text, f, fill=color, anchor="lm")


def footer(base, y, dark=False):
    """Logo-free footer line: city + WhatsApp, a thin bar strip above."""
    w = base.width
    color_bars(base, (0, y, w, y + 10))
    contact(base, w // 2, y + 62, 42, CREAM if dark else NAVY)


# ---------- the TV with a see-through screen ----------
TV_FILE = HERE / "sprites" / "tele_pantalla.png"
TV_SCREEN = {"x": 498, "y": 748, "w": 856, "h": 743, "r": 100}  # in tele_pantalla.png


def make_tv():
    """Cut the TV of the teal logo art out of its background and open its screen."""
    from scipy import ndimage
    a = np.asarray(Image.open(GEMINI / "logo_tele_verde.jpg").convert("RGB")).astype(int)
    teal = np.median(a[:30].reshape(-1, 3), axis=0)
    solid = np.abs(a - teal).max(axis=2) > 48
    solid = ndimage.binary_fill_holes(ndimage.binary_closing(solid, iterations=3))
    lab, n = ndimage.label(solid)
    sizes = ndimage.sum(solid, lab, range(n + 1))
    solid = lab == int(np.argmax(sizes))
    alpha = ndimage.gaussian_filter(solid.astype(float), 0.8)
    im = Image.fromarray(np.dstack([a, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")
    s = TV_SCREEN
    hole = Image.new("L", im.size, 255)
    ImageDraw.Draw(hole).rounded_rectangle((s["x"] + 9, s["y"] + 9, s["x"] + s["w"] - 9, s["y"] + s["h"] - 9),
                                           s["r"], fill=0)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), hole))
    box = im.getbbox()
    im = im.crop(box)
    TV_SCREEN.update(x=s["x"] - box[0], y=s["y"] - box[1])
    im.save(TV_FILE)
    (HERE / "sprites" / "tele_pantalla.json").write_text(json.dumps(TV_SCREEN))
    return im


def tv_with(screen, width):
    """The TV showing `screen` (an RGBA image), scaled to `width`."""
    tv = Image.open(TV_FILE).convert("RGBA")
    s = json.loads((HERE / "sprites" / "tele_pantalla.json").read_text())
    out = Image.new("RGBA", tv.size, (0, 0, 0, 0))
    scr = crt(cover(screen.convert("RGBA"), s["w"], s["h"]), s["r"])
    out.alpha_composite(scr, (s["x"], s["y"]))
    out.alpha_composite(tv)
    k = width / tv.width
    return out.resize((width, round(tv.height * k)), Image.LANCZOS)


def save(im, rel, quality=None):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    im = im.convert("RGB")
    if path.suffix == ".jpg":
        im.save(path, quality=quality or 92, optimize=True)
    else:
        im.save(path, optimize=True)
    return path


def test_card(w=1280, h=720):
    """T-Rex Bites' test card: color bars with the logo in a circle, like the TV of old."""
    im = Image.new("RGBA", (w, h), (20, 20, 20, 255))
    d = ImageDraw.Draw(im)
    top = [(192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0), (0, 0, 192)]
    mid = [(0, 0, 192), (19, 19, 19), (192, 0, 192), (19, 19, 19), (0, 192, 192), (19, 19, 19), (192, 192, 192)]
    bw = w / 7
    for i in range(7):
        x0, x1 = round(i * bw), round((i + 1) * bw)
        d.rectangle((x0, 0, x1, round(h * 0.67)), fill=top[i])
        d.rectangle((x0, round(h * 0.67), x1, round(h * 0.75)), fill=mid[i])
    low = [((0, 33, 76), 1.25), ((255, 255, 255), 1.25), ((50, 0, 106), 1.25), ((19, 19, 19), 3.25)]
    x = 0
    for color, k in low:
        d.rectangle((round(x), round(h * 0.75), round(x + bw * k), h), fill=color)
        x += bw * k
    r = round(h * 0.33)
    cx, cy = w // 2, round(h * 0.44)
    d.ellipse((cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10), fill=WHITE)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=CREAM, outline=NAVY, width=8)
    paste(im, logo_tele(round(r * 1.35)), cx, cy - round(r * 0.12))
    draw_text(im, (cx, cy + round(r * 0.72)), "CANAL 01", font("vcr", round(r * 0.26)), fill=NAVY)
    return im

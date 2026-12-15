"""T-Rex Bites' reels (Instagram Reels, TikTok, YouTube Shorts): 1080x1920, 30 fps,
with T-Rex Bites' own music and a short burst of static between scenes.

    python3 marketing/redes/make_reels.py [nombre]   ->  marketing/redes/salida/reels/
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (CITY, CORAL, CREAM, DEADLINE, HERE, NAVY, OUT, PRICES, ROOT, TEAL, YELLOW, art, canvas,  # noqa: E402
                 contact, cover, crt, draw_text, fit, font, logo, osd, paragraph, paste, pill, puffy, shadowed,
                 sprite)
from make_redes import STEP_COLORS, STEPS, step_art  # noqa: E402

W, H, FPS = 1080, 1920, 30
MEDIA = ROOT / "system" / "media"
MUSIC = MEDIA / "musica" / "tanda.flac"


# ---------- timing ----------
def clamp(t):
    return max(0.0, min(1.0, t))


def ease_out_back(t, s=1.70158):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def prog(f, start, length):
    return clamp((f - start) / max(1, length))


# ---------- layers (drawn once, moved per frame) ----------
def layer(draw, w=W, h=900):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw(im)
    box = im.getbbox()
    return im.crop(box) if box else im


def title_layer(lines, size, max_w=1000):
    return layer(lambda im: puffy(im, W // 2, 20, lines, size, max_w=max_w), h=size * 4)


def text_layer(text, size, kind="body", width=940, color=NAVY):
    return layer(lambda im: paragraph(im, W // 2, 10, text, size, width, fill=color, kind=kind), h=size * 6)


def pill_layer(text, size, fill=TEAL, color=CREAM):
    return layer(lambda im: pill(im, W // 2, 200, text, size, fill=fill, color=color), h=400)


def pop(c, im, x, y, t, anchor="mm"):
    """Paste `im` growing in with a little bounce (t from 0 to 1)."""
    if t <= 0:
        return
    s = max(0.02, ease_out_back(t))
    if abs(s - 1) > 0.01:
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BILINEAR)
    a = clamp(t * 3)
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    paste(c, im, x, y, anchor)


def slide(c, im, x, y, t, dx=0, dy=120, anchor="mm"):
    if t <= 0:
        return
    k = 1 - ease(t)
    im2 = im
    a = clamp(t * 2.5)
    if a < 1:
        im2 = im.copy()
        im2.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    paste(c, im2, x + dx * k, y + dy * k, anchor)


# ---------- the TV, playing a video ----------
class TV:
    def __init__(self, width):
        tv = Image.open(HERE / "sprites" / "tele_pantalla.png").convert("RGBA")
        s = json.loads((HERE / "sprites" / "tele_pantalla.json").read_text())
        k = width / tv.width
        self.frame = tv.resize((width, round(tv.height * k)), Image.LANCZOS)
        self.sx, self.sy = round(s["x"] * k), round(s["y"] * k)
        self.sw, self.sh = round(s["w"] * k) // 2 * 2, round(s["h"] * k) // 2 * 2
        self.r = round(s["r"] * k)
        self.size = self.frame.size

    def clip(self, video, start, frames):
        """Frames of a video, cut to the screen's shape (RGB arrays)."""
        cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-i", str(video), "-vf",
               f"fps={FPS},scale={self.sw}:{self.sh}:force_original_aspect_ratio=increase,crop={self.sw}:{self.sh}",
               "-frames:v", str(frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        n = len(raw) // (self.sw * self.sh * 3)
        return [np.frombuffer(raw, np.uint8, self.sw * self.sh * 3, i * self.sw * self.sh * 3)
                .reshape(self.sh, self.sw, 3) for i in range(n)]

    def still(self, image):
        """A picture on the screen, whole (bars of its own edge color around it)."""
        image = image.convert("RGB")
        bg = Image.new("RGB", (self.sw, self.sh), image.getpixel((4, image.height // 2)))
        im = fit(image, self.sw, self.sh)
        bg.paste(im, ((self.sw - im.width) // 2, (self.sh - im.height) // 2))
        return np.asarray(bg)

    def render(self, rgb):
        scr = crt(Image.fromarray(rgb).convert("RGBA"), self.r)
        out = Image.new("RGBA", self.size, (0, 0, 0, 0))
        out.alpha_composite(scr, (self.sx, self.sy))
        out.alpha_composite(self.frame)
        return out


def static_frame(seed):
    rng = np.random.default_rng(seed)
    g = rng.integers(60, 255, (H // 4, W // 4), dtype=np.uint8)
    im = Image.fromarray(np.dstack([g, g, g, np.full_like(g, 255)]), "RGBA").resize((W, H), Image.NEAREST)
    d = ImageDraw.Draw(im)
    for _ in range(4):
        y = int(rng.integers(0, H))
        d.rectangle((0, y, W, y + int(rng.integers(6, 30))), fill=(235, 235, 235, 255))
    return im


def vhs(c, f, left="PLAY", right="CH 03"):
    osd(c, (54, 150), left, 50, NAVY, glow=False, icon="play")
    osd(c, (W - 54, 150), right, 50, NAVY, anchor="rt", glow=False)
    secs = f // FPS
    osd(c, (W - 54, 1730), f"SP 0:00:{secs:02d}", 44, NAVY, anchor="rt", glow=False)


# ---------- encoding ----------
def encode(name, scenes, music_start=0.0):
    """scenes: [(frames, render(f) -> RGBA)], joined by 6 frames of static."""
    out = OUT / "reels" / f"{name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    total = sum(n for n, _ in scenes) + 6 * (len(scenes) - 1)
    secs = total / FPS
    tmp = out.with_suffix(".video.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE)
    count = 0
    for k, (n, render) in enumerate(scenes):
        if k:
            for j in range(6):
                enc.stdin.write(static_frame(count + j).convert("RGB").tobytes())
            count += 6
        for f in range(n):
            enc.stdin.write(render(f).convert("RGB").tobytes())
        count += n
    enc.stdin.close()
    enc.wait()
    # music under it, a hiss on each burst of static
    cuts = []
    t = 0
    for n, _ in scenes[:-1]:
        t += n
        cuts.append(t / FPS)
        t += 6
    hiss = "+".join(f"between(t,{c:.3f},{c + 0.2:.3f})" for c in cuts) or "0"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-ss", str(music_start), "-stream_loop", "-1",
                    "-i", str(MUSIC), "-f", "lavfi", "-t", f"{secs:.2f}", "-i", "anoisesrc=c=white:a=0.25:r=48000",
                    "-filter_complex",
                    f"[1:a]atrim=0:{secs:.2f},afade=in:d=0.3,afade=out:st={secs - 1.2:.2f}:d=1.2,volume=0.9[m];"
                    f"[2:a]volume='if({hiss},1,0)':eval=frame,aformat=channel_layouts=stereo[n];"
                    f"[m][n]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", str(out)], check=True)
    tmp.unlink()
    print("listo", out, f"{secs:.1f} s")
    return out


# ---------------------------------------------------------------- reel 1: la tele de antes
def reel_tele_de_antes():
    hook = title_layer(["¿Te acuerdas cuando", ("la tele se terminaba?", CORAL)], 92)
    rex = shadowed(sprite("trex_guinando", height=760), (12, 14))

    def s1(f):
        c = canvas(W, H)
        vhs(c, f)
        pop(c, hook, W // 2, 520, prog(f, 4, 18))
        slide(c, rex, W // 2, 1280, prog(f, 22, 18), dy=500)
        return c

    tv = TV(980)
    clips = [tv.clip(MEDIA / "comerciales" / "manos_limpias.mp4", 1.5, 95),
             tv.clip(MEDIA / "comerciales" / "dientes_fuertes.mp4", 4, 85),
             [tv.still(Image.open(MEDIA / "fin_transmision.png"))] * 80]
    top = title_layer([("Así es T-Rex Bites", TEAL)], 88)
    caps = [pill_layer("Canales con horario", 50, TEAL), pill_layer("Comerciales que enseñan", 50, CORAL),
            pill_layer("Y a la hora de dormir… se apaga", 44, YELLOW, NAVY)]
    seq = [(c, i) for i, cl in enumerate(clips) for c in cl]

    def s2(f):
        c = canvas(W, H)
        vhs(c, f + 96, right="CH 03")
        paste(c, top, W // 2, 300)
        rgb, part = seq[min(f, len(seq) - 1)]
        paste(c, tv.render(rgb), W // 2, 940)
        starts = [0, 95, 180]
        pop(c, caps[part], W // 2, 1560, prog(f, starts[part], 12))
        return c

    big = title_layer([("Anti-scroll", CORAL)], 150)
    sub = text_layer("La tele de antes, para tus hijos", 54, kind="title")
    items = [pill_layer(t, 48, fill) for t, fill in (("Sin algoritmos", TEAL), ("Sin anuncios", CORAL),
                                                     ("Sin internet", TEAL), ("Tú pones el horario", YELLOW))]
    items[3] = pill_layer("Tú pones el horario", 48, YELLOW, NAVY)

    def s3(f):
        c = canvas(W, H)
        vhs(c, f + 360)
        pop(c, big, W // 2, 520, prog(f, 0, 16))
        slide(c, sub, W // 2, 700, prog(f, 10, 14), dy=40)
        for i, it in enumerate(items):
            pop(c, it, W // 2, 920 + i * 190, prog(f, 22 + i * 14, 14))
        return c

    def s4(f):
        return cta(f, 496)

    return encode("reel_1_la_tele_de_antes", [(90, s1), (260, s2), (120, s3), (150, s4)])


_cta_cache = {}


def cta(f, offset, extra=None):
    if not _cta_cache:
        _cta_cache.update(
            logo=logo(640),
            price=pill_layer(f"Instalación desde {PRICES['instalacion']}", 52, TEAL),
            city=text_layer(f"{CITY} · retiro e instalación a domicilio", 40),
            wa=layer(lambda im: contact(im, W // 2, 60, 50), h=140),
            dead=text_layer(f"Pedidos Navidad hasta el {DEADLINE}", 40, kind="body7"),
        )
    k = _cta_cache
    c = canvas(W, H)
    vhs(c, f + offset)
    pop(c, k["logo"], W // 2, 640, prog(f, 0, 18))
    pop(c, k["price"], W // 2, 1150, prog(f, 14, 14))
    slide(c, k["city"], W // 2, 1290, prog(f, 24, 12), dy=40)
    slide(c, k["wa"], W // 2, 1420, prog(f, 30, 12), dy=40)
    slide(c, k["dead"], W // 2, 1530, prog(f, 36, 12), dy=40)
    return c


# ---------------------------------------------------------------- reel 2: cómo funciona
def reel_como_funciona():
    head = title_layer(["¿Cómo funciona", ("T-Rex Bites?", CORAL)], 104)
    rex = shadowed(sprite("trex_control", height=700), (12, 14))

    def s1(f):
        c = canvas(W, H)
        vhs(c, f)
        pop(c, head, W // 2, 520, prog(f, 2, 18))
        slide(c, rex, W // 2, 1230, prog(f, 16, 16), dy=500)
        return c

    scenes = [(70, s1)]
    for i, (_, _, title, sub) in enumerate(STEPS):
        badge = pill_layer(f"Paso {i + 1}", 52, STEP_COLORS[i], NAVY if STEP_COLORS[i] == YELLOW else CREAM)
        t = title_layer([(title, STEP_COLORS[i])], 84)
        pic = fit(step_art(i), 1040, 900)
        s = text_layer(sub, 48)

        def render(f, badge=badge, t=t, pic=pic, s=s, i=i):
            c = canvas(W, H)
            vhs(c, f + 76 + i * 96, left=f"PASO {i + 1}", right=f"{i + 1}/4")
            pop(c, badge, W // 2, 300, prog(f, 0, 12))
            slide(c, t, W // 2, 430, prog(f, 4, 12), dy=40)
            zoom = 1 + 0.04 * f / 90
            p = pic.resize((round(pic.width * zoom), round(pic.height * zoom)), Image.BILINEAR)
            slide(c, p, W // 2, 1000, prog(f, 6, 14), dx=-W if i % 2 else W, dy=0)
            slide(c, s, W // 2, 1520, prog(f, 16, 12), dy=40)
            return c
        scenes.append((90, render))
    scenes.append((140, lambda f: cta(f, 460)))
    return encode("reel_2_como_funciona", scenes, music_start=6)


# ---------------------------------------------------------------- reel 3: navidad
def reel_navidad():
    bg = cover(art("navidad_arbol_tele"), 1080, 1350)
    head = title_layer(["Esta Navidad,", ("regálale la tele", CORAL), ("de antes", CORAL)], 100)

    def s1(f):
        c = canvas(W, H)
        z = 1 + 0.06 * f / 150
        b = bg.resize((round(bg.width * z), round(bg.height * z)), Image.BILINEAR)
        paste(c, b, W // 2, 1120)
        pop(c, head, W // 2, 320, prog(f, 6, 18))
        return c

    rex = shadowed(sprite("trex_navidad", height=820), (12, 14))
    dead = title_layer(["Pedidos hasta el", (DEADLINE, CORAL)], 100)
    cupos = text_layer(f"Cupos limitados · {CITY}", 50)

    def s2(f):
        c = canvas(W, H)
        osd(c, (60, 150), "REC", 60, NAVY, glow=False, icon="rec")
        osd(c, (W - 60, 150), "DIC 2026", 60, NAVY, anchor="rt", glow=False)
        pop(c, dead, W // 2, 420, prog(f, 0, 16))
        bounce = abs(np.sin(f / 7)) * 30
        slide(c, rex, W // 2, 1060 - bounce, prog(f, 10, 16), dy=600)
        slide(c, cupos, W // 2, 1560, prog(f, 24, 12), dy=40)
        return c

    return encode("reel_3_navidad", [(150, s1), (120, s2), (140, lambda f: cta(f, 276))], music_start=12)


REELS = {"1": reel_tele_de_antes, "2": reel_como_funciona, "3": reel_navidad}

if __name__ == "__main__":
    for key in (sys.argv[1:] or list(REELS)):
        REELS[key]()

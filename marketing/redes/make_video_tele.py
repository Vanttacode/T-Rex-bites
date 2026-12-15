"""Video "Así funciona": a TV in the middle that switches channels, with a burst of
static on the screen at each change, showing classic public-domain cartoons
(1933-1936, see dibujos/CREDITOS.md), a T-Rex commercial and the channel's own
screens. 1080x1920, 30 fps, no sound.

    python3 marketing/redes/make_video_tele.py   ->  salida/reels/video_asi_funciona.mp4
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import CORAL, CREAM, HERE, NAVY, OUT, TEAL, YELLOW, canvas, font, osd, paste, pill, shadowed, sprite  # noqa: E402
from make_reels import FPS, H, MEDIA, TV, W, cta, ease, pop, prog, slide, title_layer, vhs  # noqa: E402

DIBUJOS = HERE / "dibujos"
STATIC = 9          # frames of static at each channel change
TV_W, TV_Y = 960, 560

# (frames, kind, source, start second, title lines, on-screen channel label)
SEGMENTS = [
    (80, "intro", "bienvenida.png", 0, ["¿Cómo funciona", ("T-Rex Bites?", CORAL)], None),
    (120, "video", DIBUJOS / "balloon_land_1935_b.mp4", 0.5,
     ["Prendes la tele", ("y ya hay algo dando", TEAL)], "CANAL 2 · DIBUJOS"),
    (110, "video", DIBUJOS / "jack_and_the_beanstalk_1933.mp4", 1,
     ["Cambias de canal", ("desde el celular", TEAL)], "CANAL 3 · CUENTOS"),
    (130, "video", MEDIA / "comerciales" / "manos_limpias.mp4", 0,
     ["Entre programas,", ("comerciales de hábitos", CORAL)], "TANDA T-REX"),
    (110, "video", DIBUJOS / "the_little_stranger_1936_b.mp4", 0.5,
     ["Cada canal con", ("su horario", TEAL)], "CANAL 4 · CLÁSICOS"),
    (80, "still", "a_continuacion.png", 0, ["Cortinillas como", ("la tele de antes", YELLOW)], None),
    (110, "video", DIBUJOS / "somewhere_in_dreamland_1936.mp4", 1,
     ["Solo lo que tú eliges.", ("Sin algoritmo.", CORAL)], "CANAL 5 · PELÍCULA"),
    (100, "end", "fin_transmision.png", 0, ["A la hora de dormir:", ("fin de transmisiones", CORAL)], None),
]
CTA_FRAMES = 150


def static_screen(tv, seed):
    rng = np.random.default_rng(seed)
    g = rng.integers(40, 255, (tv.sh // 3, tv.sw // 3), dtype=np.uint8)
    im = Image.fromarray(g).resize((tv.sw, tv.sh), Image.NEAREST).convert("RGB")
    d = ImageDraw.Draw(im)
    for _ in range(3):
        y = int(rng.integers(0, tv.sh))
        d.rectangle((0, y, tv.sw, y + int(rng.integers(8, 40))), fill=(230, 230, 230))
    return np.asarray(im)


def screen_osd(rgb, label, number, f):
    """The TV's own green on-screen text: channel number and name, the first 2 seconds."""
    if f > 60:
        return rgb
    im = Image.fromarray(rgb).convert("RGBA")
    s = im.width / 760
    osd(im, (im.width - round(34 * s), round(30 * s)), number, round(58 * s), (190, 255, 170), anchor="rt")
    if label:
        osd(im, (round(36 * s), im.height - round(40 * s)), label, round(44 * s), (190, 255, 170), anchor="lb")
    return np.asarray(im.convert("RGB"))


def squash(rgb, k):
    """CRT turning on/off: the picture squashed to a bright line (k from 0 to 1 = full)."""
    h, w = rgb.shape[:2]
    out = np.zeros_like(rgb)
    if k <= 0:
        return out
    nh = max(2, round(h * k))
    nw = w if k > 0.08 else max(2, round(w * k / 0.08))
    im = Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR)
    a = np.asarray(im).astype(np.int16) + round(160 * (1 - k))
    y0, x0 = (h - nh) // 2, (w - nw) // 2
    out[y0:y0 + nh, x0:x0 + nw] = a.clip(0, 255).astype(np.uint8)
    return out


def main():
    tv = TV(TV_W)
    rex = shadowed(sprite("trex_control", height=330), (8, 10))
    remote = Image.new("RGBA", (520, 200), (0, 0, 0, 0))
    pill(remote, 260, 90, "CANAL  +", 56, fill=YELLOW, color=NAVY)
    remote = remote.crop(remote.getbbox())
    titles = [title_layer(seg[4], 84, max_w=1000) for seg in SEGMENTS]

    out = OUT / "reels" / "video_asi_funciona.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    g = 0
    channel = 1
    for i, (n, kind, src, start, _, label) in enumerate(SEGMENTS):
        if kind == "video":
            frames = tv.clip(src, start, n)
            frames += [frames[-1]] * (n - len(frames))
            channel += 1
        else:
            still = tv.still(Image.open(MEDIA / src))
            frames = [still] * n
        number = f"CH {channel:02d}" if kind == "video" else ("CH --" if kind != "intro" else "CH 01")
        switch = i > 0
        for f in range(n):
            rgb = frames[f]
            if switch and f < STATIC:
                rgb = static_screen(tv, g)
            else:
                rgb = screen_osd(rgb, label, number, f - (STATIC if switch else 0))
            if kind == "intro" and f < 14:
                rgb = squash(rgb, ease(f / 14))
            if kind == "end" and f >= n - 18:
                rgb = squash(rgb, 1 - (f - (n - 18)) / 14)
            c = canvas(W, H)
            vhs(c, g, right=number)
            pop(c, titles[i], W // 2, 380, prog(f, 0, 14))
            paste(c, tv.render(rgb), W // 2, TV_Y, "mt")
            if switch and kind == "video" and f < 34:
                k = prog(f, 0, 8) if f < 26 else 1 - prog(f, 26, 8)
                slide(c, remote, W // 2 + 150, 1640, k, dy=60)
            slide(c, rex, 190, 1870, prog(g, 20, 20), dy=200, anchor="mb")
            enc.stdin.write(c.convert("RGB").tobytes())
            g += 1
    for f in range(CTA_FRAMES):
        enc.stdin.write(cta(f, g).convert("RGB").tobytes())
    enc.stdin.close()
    enc.wait()
    print("listo", out, f"{(g + CTA_FRAMES) / FPS:.1f} s")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""T-Rex Bites' own music: cheerful 8-bit tunes made here, note by note, so
there are no copyright worries. Also the little sound effects of the commercials.

    python3 branding/musica.py      writes system/media/musica/*.flac

tanda.flac    30 s, loops cleanly: the music under breaks and cortinillas
comercial.flac 12 s: the bed of the commercials (ends on a chord)
"""
import subprocess
import wave
from pathlib import Path

import numpy as np

RATE = 44100
OUT = Path(__file__).resolve().parent.parent / "system" / "media" / "musica"

# C major, happy and simple. (note, beats); None = rest
NOTES = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def freq(name):
    note, octave = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((NOTES[note] + 12 * (octave + 1) - 69) / 12)


def tone(f, seconds, shape="square", duty=0.5, vol=0.3, attack=0.005, release=0.06):
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    if f is None:
        return np.zeros(n)
    phase = (t * f) % 1.0
    if shape == "square":
        w = np.where(phase < duty, 1.0, -1.0)
    elif shape == "triangle":
        w = 4 * np.abs(phase - 0.5) - 1
    elif shape == "sine":
        w = np.sin(2 * np.pi * f * t)
    else:  # noise, for the drums
        w = np.random.default_rng(int(f)).uniform(-1, 1, n)
    env = np.ones(n)
    a, r = min(n, int(RATE * attack)), min(n, int(RATE * release))
    if a:
        env[:a] = np.linspace(0, 1, a)
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    return w * env * vol


def line(notes, beat, **kw):
    return np.concatenate([tone(freq(n) if n else None, b * beat, **kw) for n, b in notes])


def drums(beats, beat):
    # kick (a quick falling sine) every other beat, a short hat between beats
    t = np.arange(int(RATE * 0.12)) / RATE
    kick = np.sin(2 * np.pi * (120 - 400 * t) * t) * np.exp(-t * 30) * 0.5
    out = []
    for i in range(beats):
        bar = np.zeros(int(RATE * beat))
        if i % 2 == 0:
            bar[:len(kick)] += kick[:len(bar)]
        hat = tone(7 + i, 0.03, shape="noise", vol=0.12, release=0.02)
        mid = len(bar) // 2
        bar[mid:mid + len(hat)] += hat[:len(bar) - mid]
        out.append(bar)
    return np.concatenate(out)


MELODY = [  # 8 bars of 4 beats
    ("C5", 1), ("E5", 1), ("G5", 1), ("E5", 1),
    ("F5", 1), ("A5", 1), ("G5", 2),
    ("E5", 1), ("G5", 1), ("C6", 1), ("G5", 1),
    ("A5", 1), ("F5", 1), ("G5", 2),
    ("C5", 0.5), ("D5", 0.5), ("E5", 1), ("G5", 1), ("E5", 1),
    ("F5", 1), ("D5", 1), ("E5", 2),
    ("D5", 1), ("F5", 1), ("A5", 1), ("G5", 1),
    ("E5", 1), ("D5", 1), ("C5", 2),
]
BASS = [(n, 2) for n in ["C3", "G2", "F2", "G2", "A2", "F2", "G2", "C3"] for _ in range(2)]
ARP_CHORDS = ["C", "F", "C", "F", "C", "F", "G", "C"]
CHORD = {"C": ["C4", "E4", "G4"], "F": ["F4", "A4", "C5"], "G": ["G4", "B4", "D5"]}


def arp(beat):
    notes = []
    for c in ARP_CHORDS:
        for i in range(8):
            notes.append((CHORD[c][i % 3], 0.5))
    return line(notes, beat, shape="square", duty=0.25, vol=0.07, release=0.03)


def mix(*tracks):
    n = max(len(t) for t in tracks)
    out = np.zeros(n)
    for t in tracks:
        out[:len(t)] += t
    return out


def song(beat):
    """32 beats: melody, bass, arpeggio and drums."""
    return mix(line(MELODY, beat, duty=0.5, vol=0.16),
               line(BASS, beat, shape="triangle", vol=0.3),
               arp(beat),
               drums(32, beat))


def to_stereo(x, width=0.002):
    shift = int(RATE * width)
    right = np.concatenate([np.zeros(shift), x[:-shift]])
    return np.stack([x, right * 0.9 + x * 0.1], axis=1)


def normalize(x, peak=0.89):
    return x / max(1e-9, np.abs(x).max()) * peak


def save(path, x):
    """WAV, or FLAC (smaller, still lossless) when path ends in .flac."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".flac":
        wav = path.with_suffix(".tmp.wav")
        save(wav, x)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "flac", str(path)], check=True)
        wav.unlink()
        return
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2 if x.ndim == 2 else 1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def fit(x, seconds):
    n = int(RATE * seconds)
    return np.concatenate([x, np.zeros(max(0, n - len(x)))])[:n]


def tanda():
    beat = 30 / 32 / 2  # 64 beats in 30 s: 128 bpm, two times round
    one = song(beat)
    return to_stereo(normalize(fit(np.concatenate([one, one]), 30)))


def comercial(seconds=12):
    beat = 0.375  # 160 bpm
    body = song(beat)[: int(RATE * (seconds - 2))]
    fade = int(RATE * 0.3)
    body[-fade:] *= np.linspace(1, 0, fade)
    # the last two seconds: a bright final chord
    end = mix(*[tone(freq(n), 2.0, shape="square", duty=0.25, vol=0.1, release=1.2)
                for n in ["C4", "E4", "G4", "C5"]], tone(freq("C3"), 2.0, shape="triangle", vol=0.3, release=1.2))
    return normalize(np.concatenate([body, end]))


# ---------- effects ----------

def pop(seed):
    """A soap bubble: a short upward blip."""
    rnd = np.random.default_rng(seed)
    d = 0.07
    t = np.arange(int(RATE * d)) / RATE
    f0 = rnd.uniform(500, 900)
    return np.sin(2 * np.pi * (f0 + 5000 * t) * t) * np.exp(-t * 45) * 0.5


def chime():
    t = np.arange(int(RATE * 1.4)) / RATE
    bell = sum(np.sin(2 * np.pi * f * t) * a for f, a in [(1568, 0.5), (2093, 0.35), (3136, 0.2)])
    return bell * np.exp(-t * 3.5) * 0.6


def whoosh(seconds=0.35):
    n = int(RATE * seconds)
    noise = np.random.default_rng(3).uniform(-1, 1, n)
    kernel = np.ones(30) / 30
    smooth = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return smooth * env * 1.2


def brush(seed=0, seconds=0.16):
    """One stroke of a toothbrush: a short scratchy shhk."""
    n = int(RATE * seconds)
    noise = np.random.default_rng(seed).uniform(-1, 1, n)
    hiss = noise - np.convolve(noise, np.ones(6) / 6, mode="same")  # keep the high part
    env = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return hiss * env * 0.55


def boing(seconds=0.3):
    """A little bounce, for the sugar monsters."""
    t = np.arange(int(RATE * seconds)) / RATE
    f = 220 + 260 * np.sin(np.pi * t / seconds)
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / RATE)) * np.exp(-t * 9) * 0.18


def place(track, clip, at):
    i = int(RATE * at)
    end = min(len(track), i + len(clip))
    track[i:end] += clip[: end - i]


def main():
    save(OUT / "tanda.flac", tanda())
    save(OUT / "comercial.flac", to_stereo(comercial()))
    print(OUT)


if __name__ == "__main__":
    main()

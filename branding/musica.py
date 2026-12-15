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


# a second tune, bouncier, in G: for commercials that should not sound like the others
MELODY_2 = [  # 8 bars of 4 beats
    ("G4", 0.5), ("B4", 0.5), ("D5", 1), ("B4", 0.5), ("D5", 0.5), ("G5", 1),
    ("E5", 1), ("C5", 1), ("E5", 1), (None, 1),
    ("D5", 0.5), ("E5", 0.5), ("D5", 1), ("B4", 1), ("G4", 1),
    ("A4", 1), ("B4", 0.5), ("C5", 0.5), ("D5", 2),
    ("G5", 1), ("F#5", 0.5), ("E5", 0.5), ("D5", 1), ("B4", 1),
    ("C5", 1), ("E5", 1), ("G5", 1), ("E5", 1),
    ("D5", 0.5), ("C5", 0.5), ("B4", 1), ("A4", 1), ("D5", 1),
    ("G4", 1), ("B4", 1), ("G4", 2),
]
CHORD_2 = {"G": ["G3", "D4"], "C": ["C3", "G3"], "D": ["D3", "A3"], "E": ["E3", "B3"]}
BARS_2 = ["G", "C", "G", "D", "G", "C", "D", "G"]


def song2(beat):
    """32 beats: hopping bass (root, fifth), offbeat chords and drums."""
    bass = line([(CHORD_2[c][i % 2], 1) for c in BARS_2 for i in range(4)], beat, shape="triangle", vol=0.3)
    stabs = []
    for c in BARS_2:
        root = {"G": ["G4", "B4", "D5"], "C": ["C5", "E5", "G5"], "D": ["D5", "F#5", "A5"]}[c]
        for _ in range(4):
            stabs += [(None, 0.5)] + [(root[1], 0.5)]
    return mix(line(MELODY_2, beat, duty=0.125, vol=0.15, release=0.04),
               bass,
               line(stabs, beat, duty=0.25, vol=0.06, release=0.05),
               drums(32, beat))


# a third tune, fast and rhythmic, in F: for the commercials about moving
MELODY_3 = [  # 8 bars of 4 beats
    ("F5", 0.5), ("F5", 0.5), ("A5", 0.5), ("C6", 0.5), ("A5", 1), ("F5", 1),
    ("G5", 0.5), ("G5", 0.5), ("A#5", 0.5), ("D6", 0.5), ("C6", 2),
    ("A5", 0.5), ("C6", 0.5), ("A5", 0.5), ("F5", 0.5), ("G5", 1), ("E5", 1),
    ("F5", 0.5), ("G5", 0.5), ("A5", 1), ("C5", 2),
    ("D5", 0.5), ("F5", 0.5), ("A5", 1), ("D5", 0.5), ("F5", 0.5), ("A5", 1),
    ("A#5", 0.5), ("A5", 0.5), ("G5", 0.5), ("F5", 0.5), ("G5", 2),
    ("A5", 0.5), ("G5", 0.5), ("F5", 0.5), ("E5", 0.5), ("D5", 1), ("E5", 1),
    ("F5", 1), ("C6", 1), ("F5", 2),
]
BARS_3 = ["F", "Bb", "F", "C", "Dm", "Bb", "C", "F"]
ROOTS_3 = {"F": "F2", "Bb": "A#2", "C": "C3", "Dm": "D3"}


def song3(beat):
    """32 beats: driving eighth-note bass, the tune doubled an octave down, busy drums."""
    bass = line([(ROOTS_3[c], 0.5) for c in BARS_3 for _ in range(8)], beat, shape="triangle", vol=0.3, release=0.03)
    low = [(n[:-1] + str(int(n[-1]) - 1) if n else None, b) for n, b in MELODY_3]
    return mix(line(MELODY_3, beat, duty=0.25, vol=0.14, release=0.03),
               line(low, beat, duty=0.5, vol=0.05, release=0.03),
               bass,
               drums(32, beat), np.roll(drums(32, beat), int(RATE * beat / 2)) * 0.5)  # double-time feel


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


def comercial(seconds=12, tune=1):
    """tune 1: the T-Rex Bites song (160 bpm); 2: the bouncier one (150 bpm, in G);
    3: the fast one (176 bpm, in F)."""
    beat = {1: 0.375, 2: 0.4, 3: 60 / 176}[tune]
    body = {1: song, 2: song2, 3: song3}[tune](beat)[: int(RATE * (seconds - 2))]
    fade = int(RATE * 0.3)
    body[-fade:] *= np.linspace(1, 0, fade)
    # the last two seconds: a bright final chord
    chord, low = {1: (["C4", "E4", "G4", "C5"], "C3"), 2: (["G4", "B4", "D5", "G5"], "G2"),
                  3: (["F4", "A4", "C5", "F5"], "F2")}[tune]
    end = mix(*[tone(freq(n), 2.0, shape="square", duty=0.25, vol=0.1, release=1.2)
                for n in chord], tone(freq(low), 2.0, shape="triangle", vol=0.3, release=1.2))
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


def crunch(seed=0):
    """A crunchy bite: two quick noise bursts."""
    rng = np.random.default_rng(seed)
    out = []
    for k in range(3):
        n = int(RATE * 0.045)
        t = np.arange(n) / RATE
        out += [rng.uniform(-1, 1, n) * np.exp(-t * 60) * 0.5, np.zeros(int(RATE * 0.02))]
    return np.concatenate(out)


def powerup():
    """Arcade power-up: a fast rising arpeggio."""
    notes = ["C5", "E5", "G5", "C6", "E6", "G6", "C7"]
    return np.concatenate([tone(freq(n), 0.06, duty=0.25, vol=0.25, release=0.02) for n in notes]
                          + [tone(freq("C7"), 0.3, duty=0.25, vol=0.2, release=0.25)])


def fanfare():
    """Ta-da: three quick notes and a long one."""
    notes = [("C5", 0.09), ("E5", 0.09), ("G5", 0.09), ("C6", 0.6)]
    return np.concatenate([mix(tone(freq(n), d, duty=0.5, vol=0.2, release=0.03 if d < 0.3 else 0.4),
                               tone(freq(n) / 2, d, shape="triangle", vol=0.15, release=0.03 if d < 0.3 else 0.4))
                           for n, d in notes])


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

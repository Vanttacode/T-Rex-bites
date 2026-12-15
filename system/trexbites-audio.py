#!/usr/bin/env python3
"""Send the TV's sound to HDMI (or back to the computer's speakers).

Many computers start their sound card in an "analog only" profile: then the
HDMI output doesn't even exist as a sink, so choosing it isn't enough. This
switches the card to an HDMI profile whose port has something plugged in,
makes its sink the default and moves what is already playing to it.

    trexbites-audio tv       # HDMI / DisplayPort, if a screen with sound is connected
    trexbites-audio local    # the computer's own speakers / headphones
    trexbites-audio status   # prints JSON: cards, profiles, default sink

Uses pactl (pulseaudio-utils), which talks to PipeWire. Prints one JSON line.
Exit code 0 also when there is nothing to do; 2 when no HDMI sound was found.
"""

import json
import subprocess
import sys

DIGITAL = ("hdmi", "displayport", "iec958-hdmi", "dp")


def pactl(*args):
    result = subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=10)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"pactl {' '.join(args)} falló")
    return result.stdout


def pactl_json(*args):
    return json.loads(pactl("-f", "json", *args) or "[]")


def is_digital(name):
    name = name.lower()
    return any(word in name for word in ("hdmi", "displayport")) or ":dp" in name


def available(profile):
    # "yes", "no" or "unknown" (some drivers can't tell: worth a try)
    return str(profile.get("available", "unknown")).lower() not in ("no", "false")


def pick_profile(card, want):
    """The best output profile of a card for "tv" or "local", or None."""
    profiles = card.get("profiles") or {}
    candidates = []
    for name, info in profiles.items():
        if name == "off" or not info.get("sinks"):
            continue
        if is_digital(name) != (want == "tv"):
            continue
        if not available(info):
            continue
        # prefer: output only (no microphone), then the driver's priority
        candidates.append((("input:" not in name), int(info.get("priority", 0)), name))
    if not candidates:
        return None
    return max(candidates)[2]


def sinks():
    return pactl_json("list", "sinks")


def default_sink():
    try:
        return pactl("get-default-sink").strip()
    except RuntimeError:
        return ""


def move_everything_to(sink_name):
    for item in pactl_json("list", "sink-inputs"):
        try:
            pactl("move-sink-input", str(item["index"]), sink_name)
        except (RuntimeError, KeyError):
            pass


def switch(want):
    changed = False
    for card in pactl_json("list", "cards"):
        active = card.get("active_profile", "")
        right_kind = active != "off" and is_digital(active) == (want == "tv") and available(
            (card.get("profiles") or {}).get(active, {}))
        if right_kind:
            continue
        profile = pick_profile(card, want)
        if profile and profile != active:
            pactl("set-card-profile", card["name"], profile)
            changed = True
            # only one card for the TV's sound
            if want == "tv":
                break
    chosen = None
    for sink in sinks():
        name = sink.get("name", "")
        if is_digital(name) == (want == "tv"):
            chosen = name
            break
    if chosen is None:
        return {"ok": False, "want": want, "changed": changed, "default": default_sink()}
    if default_sink() != chosen:
        pactl("set-default-sink", chosen)
        move_everything_to(chosen)
        changed = True
    return {"ok": True, "want": want, "changed": changed, "default": chosen}


def status():
    cards = [{"name": c.get("name"), "active": c.get("active_profile"),
              "profiles": {n: {"available": p.get("available"), "sinks": p.get("sinks")}
                           for n, p in (c.get("profiles") or {}).items()}}
             for c in pactl_json("list", "cards")]
    return {"default": default_sink(), "sinks": [s.get("name") for s in sinks()], "cards": cards}


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else "status"
    try:
        result = status() if want == "status" else switch(want)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        print(json.dumps({"ok": False, "error": str(e)[:300]}))
        sys.exit(1)
    print(json.dumps(result))
    sys.exit(0 if want == "status" or result.get("ok") else 2)


if __name__ == "__main__":
    main()

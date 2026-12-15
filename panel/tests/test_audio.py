"""system/trexbites-audio.py: which sound card profile sends the sound to the TV."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "trexbites_audio", Path(__file__).resolve().parents[2] / "system" / "trexbites-audio.py")
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)

CARD = {"name": "alsa_card.pci", "active_profile": "output:analog-stereo+input:analog-stereo", "profiles": {
    "off": {"sinks": 0, "available": "yes", "priority": 0},
    "output:analog-stereo+input:analog-stereo": {"sinks": 1, "available": "yes", "priority": 6565},
    "output:analog-stereo": {"sinks": 1, "available": "yes", "priority": 6500},
    "output:hdmi-stereo": {"sinks": 1, "available": "no", "priority": 5900},
    "output:hdmi-stereo-extra1": {"sinks": 1, "available": "yes", "priority": 5700},
    "output:hdmi-stereo-extra1+input:analog-stereo": {"sinks": 1, "available": "yes", "priority": 5765},
}}


def test_picks_the_connected_hdmi_port():
    # extra1 is where the TV is plugged in; hdmi-stereo (nothing connected) is skipped
    assert audio.pick_profile(CARD, "tv") == "output:hdmi-stereo-extra1"


def test_back_to_the_speakers():
    assert audio.pick_profile(CARD, "local") == "output:analog-stereo"


def test_unknown_availability_is_worth_a_try():
    card = {"profiles": {"output:hdmi-surround": {"sinks": 1, "available": "unknown", "priority": 1}}}
    assert audio.pick_profile(card, "tv") == "output:hdmi-surround"


def test_no_hdmi_at_all():
    card = {"profiles": {"output:analog-stereo": {"sinks": 1, "available": "yes", "priority": 1}}}
    assert audio.pick_profile(card, "tv") is None

"""Guía button of the remote; conversions keep every audio and subtitle track."""

import json
import shutil
import subprocess

import pytest

from trexbites_panel import media


def test_guide_button_says_when_guide_is_off(env):
    from conftest import login
    c = env["client"]
    login(c)
    r = c.post("/api/remote/guide")
    assert r.status_code == 400 and "Guía de canales" in r.json()["detail"]


def test_conversion_keeps_languages_and_text_subtitles(tmp_path):
    info = {"vcodec": "hevc", "acodec": "ac3", "height": 1080, "audio_tracks": 2,
            "acodecs": ["ac3", "aac"], "text_subs": [3, 4]}
    cmd = media.ffmpeg_command(tmp_path / "a.mkv", tmp_path / "o", info, True, True)
    assert "0:a?" in cmd and "0:3" in cmd and "0:4" in cmd and "mov_text" in cmd and "-sn" not in cmd
    plain = {"vcodec": "h264", "acodec": "aac", "height": 720}
    cmd = media.ffmpeg_command(tmp_path / "a.mp4", tmp_path / "o", plain, True, True)
    assert "-sn" in cmd and "0:a?" in cmd


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_real_conversion_keeps_tracks(tmp_path):
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHola\n")
    src = tmp_path / "peli.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:d=2", "-f", "lavfi", "-i", "sine=f=880:d=2", "-i", str(srt),
                    "-map", "0", "-map", "1", "-map", "2", "-map", "3", "-c:v", "libx264", "-c:a", "ac3",
                    "-c:s", "srt", "-metadata:s:a:0", "language=spa", "-metadata:s:a:1", "language=eng",
                    str(src)], check=True)
    info = media.MediaInfo(tmp_path / "cache.json")
    probed = info.probe(src)
    assert probed["audio_tracks"] == 2 and len(probed["text_subs"]) == 1
    conv = media.Converter(info, lambda: {"convert": True, "normalize": True})
    out = conv.process(src)
    streams = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(out)],
                                        capture_output=True, text=True).stdout)["streams"]
    kinds = [s["codec_type"] for s in streams]
    assert kinds.count("audio") == 2 and kinds.count("subtitle") == 1
    assert [s.get("tags", {}).get("language") for s in streams if s["codec_type"] == "audio"] == ["spa", "eng"]

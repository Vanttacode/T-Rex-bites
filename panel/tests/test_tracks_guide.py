"""Idioma, Subtítulos and Guía buttons of the remote."""

import asyncio
import json
import shutil
import subprocess

import pytest

from trexbites_panel import fs42, media


class FakeMpv:
    """A tiny mpv JSON-IPC server on a unix socket."""

    def __init__(self, tracks):
        self.tracks = tracks
        self.shown = []

    async def handle(self, reader, writer):
        while line := await reader.readline():
            msg = json.loads(line)
            cmd, rid = msg["command"], msg["request_id"]
            writer.write(b'{"event":"property-change"}\n')  # noise mpv may send
            data = None
            if cmd[0] == "get_property" and cmd[1] == "track-list":
                data = self.tracks
            elif cmd[0] == "set_property" and cmd[1] in ("aid", "sid"):
                kind = "audio" if cmd[1] == "aid" else "sub"
                for t in self.tracks:
                    if t["type"] == kind:
                        t["selected"] = t["id"] == cmd[2]
            elif cmd[0] == "show-text":
                self.shown.append(cmd[1])
            writer.write((json.dumps({"request_id": rid, "error": "success", "data": data}) + "\n").encode())
            await writer.drain()
        writer.close()


def run_with_mpv(tmp_path, tracks, actions):
    (tmp_path / "runtime").mkdir()
    fake = FakeMpv(tracks)
    client = fs42.FS42Client("http://127.0.0.1:1", tmp_path)

    async def go():
        server = await asyncio.start_unix_server(fake.handle, path=str(tmp_path / "runtime" / "mpv.socket"))
        async with server:
            return [(await client.remote(a))["message"] for a in actions]

    return asyncio.run(go()), fake


def test_language_cycles_and_says_it(tmp_path):
    tracks = [
        {"id": 1, "type": "video", "selected": True},
        {"id": 1, "type": "audio", "lang": "spa", "selected": True},
        {"id": 2, "type": "audio", "lang": "eng", "selected": False},
    ]
    said, fake = run_with_mpv(tmp_path, tracks, ["audio", "audio"])
    assert said == ["Idioma: Inglés · 2 de 2", "Idioma: Español · 1 de 2"]
    assert fake.shown == said


def test_one_language_and_no_subtitles(tmp_path):
    tracks = [{"id": 1, "type": "audio", "lang": "und", "selected": True}]
    said, _ = run_with_mpv(tmp_path, tracks, ["audio", "subtitles"])
    assert said == ["Este video tiene un solo idioma", "Este video no trae subtítulos"]


def test_subtitles_cycle_through_off(tmp_path):
    tracks = [
        {"id": 1, "type": "sub", "lang": "es", "selected": False},
        {"id": 2, "type": "sub", "lang": "en", "title": "SDH", "selected": False},
    ]
    said, _ = run_with_mpv(tmp_path, tracks, ["subtitles"] * 4)
    assert said == ["Subtítulos: Español · 1 de 2", "Subtítulos: Inglés (SDH) · 2 de 2",
                    "Subtítulos: apagados", "Subtítulos: Español · 1 de 2"]


def test_no_player_socket_falls_back_to_fieldstation42(tmp_path, monkeypatch):
    client = fs42.FS42Client("http://127.0.0.1:1", tmp_path)
    called = []

    async def fake_request(method, path, **kw):
        called.append(path)
        return {"status": "ok"}

    monkeypatch.setattr(client, "request", fake_request)
    asyncio.run(client.remote("subtitles"))
    assert called == ["/player/mpv/cycle-subtitles"]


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

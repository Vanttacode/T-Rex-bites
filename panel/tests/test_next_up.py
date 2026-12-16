"""'A continuación': each block opens with bits of its program."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from trexbites_panel import channels, media, migrate, nextup

REPO = Path(__file__).resolve().parents[2]


def test_pick_bits_spreads_over_videos():
    bits = nextup.pick_bits([(Path("a.mp4"), 600), (Path("b.mp4"), 300)])
    assert len(bits) == nextup.BITS
    assert {p.name for p, _ in bits} == {"a.mp4", "b.mp4"}
    for path, start in bits:
        assert 0 < start < (600 if path.name == "a.mp4" else 300) - nextup.BIT_SECONDS
    # a single video: different moments
    one = nextup.pick_bits([(Path("a.mp4"), 1200)])
    assert len({s for _, s in one}) == nextup.BITS
    assert nextup.pick_bits([(Path("tiny.mp4"), 3)]) == []


def test_old_channels_get_next_up_once(tmp_path):
    conf = {"network_name": "T", "network_type": "standard", "content_dir": "catalog/biblioteca",
            "trexbites": {"kind": "schedule"},
            "monday": {"7": {"tags": "manana"}, "8": {"tags": "manana", "continued": True},
                       "10": {"tags": ["dibujos", "peliculas"], "random_tags": True},
                       "12": {"tags": "peliculas", "start_bump": "canales/t/fijos/intro.mp4"},
                       "20": {"event": "signoff"}}}
    path = tmp_path / "t.json"
    path.write_text(json.dumps({"station_conf": conf}))
    assert migrate.add_next_up(tmp_path) == 1
    week = json.loads(path.read_text())["station_conf"]["monday"]
    assert week["7"]["start_bump"] == "../a_continuacion/manana"
    assert "start_bump" not in week["8"]
    assert week["10"]["start_bump"] == "../a_continuacion/dibujos"
    assert week["12"]["start_bump"] == "canales/t/fijos/intro.mp4"  # the person's own video stays
    assert migrate.add_next_up(tmp_path) == 0
    stations = [json.loads(path.read_text())["station_conf"]]
    assert channels.next_up_tags(stations) == ["manana", "dibujos"]
    # turned off: no clips
    # until each clip is made, the generic one: FieldStation42 needs at least one
    generic = tmp_path / "_a_continuacion_trexbites.mp4"
    generic.write_bytes(b"generic")
    fs42 = tmp_path / "fs42"
    assert channels.fill_next_up(stations, fs42, generic) == 2
    clip = fs42 / "catalog" / "a_continuacion" / "manana" / nextup.CLIP_NAME
    assert clip.read_bytes() == b"generic"
    clip.write_bytes(b"own")
    assert channels.fill_next_up(stations, fs42, generic) == 0 and clip.read_bytes() == b"own"
    assert channels.fill_next_up(stations, tmp_path / "other", tmp_path / "missing.mp4") == 0
    stations[0]["trexbites"]["a_continuacion"] = False
    assert channels.next_up_tags(stations) == []


def test_turning_next_up_off_and_on(env):
    from conftest import login
    c = env["client"]
    login(c)
    name = "Mi canal"
    ch = [x for x in c.get("/api/channels").json()["channels"] if x["name"] == name][0]
    assert ch["next_up"] is True
    body = {"long_name": ch["long_name"], "number": ch["number"], "next_up": False}
    assert c.put(f"/api/channels/{name}", json=body).status_code == 200
    ch = [x for x in c.get("/api/channels").json()["channels"] if x["name"] == name][0]
    assert ch["next_up"] is False
    stations = channels.load_stations(env["fs42"] / "confs")
    assert channels.next_up_tags([s for s in stations if s["network_name"] == name]) == []
    body["next_up"] = True
    assert c.put(f"/api/channels/{name}", json=body).status_code == 200
    stations = channels.load_stations(env["fs42"] / "confs")
    assert channels.next_up_tags([s for s in stations if s["network_name"] == name])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_real_clip(tmp_path):
    vids = []
    for i, (color, audio) in enumerate((("red", True), ("blue", False))):
        v = tmp_path / f"ep{i}.mp4"
        cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=25:d=20,hue=s=0" if i else
               "testsrc2=size=640x360:rate=25:d=20"]
        if audio:
            cmd += ["-f", "lavfi", "-i", "sine=f=330:d=20"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(v)]
        subprocess.run(cmd, check=True)
        vids.append(v)
    assets = tmp_path / "assets"
    assets.mkdir()
    for f in ("a_continuacion_marco.png", "a_continuacion.json"):
        shutil.copy(REPO / "system" / "media" / f, assets / f)
    fs42 = tmp_path / "fs42"
    new = []
    maker = nextup.NextUp(fs42, assets, REPO / "panel" / "static" / "fonts" / "fredoka-latin-700-normal.woff2",
                          lambda tag: vids, lambda tag: "Dinosaurios", media.MediaInfo(tmp_path / "c.json"),
                          on_new=new.append)
    folder = fs42 / "catalog" / "a_continuacion" / "dibujos__dinos"
    generic = tmp_path / "generic.mp4"
    generic.write_bytes(b"generic")
    assert nextup.place_fallback(folder, generic)
    clip = maker.make("dibujos/dinos")  # replaces the generic clip and still counts as the first
    assert clip == fs42 / "catalog" / "a_continuacion" / "dibujos__dinos" / "a_continuacion.mp4"
    assert new == ["dibujos/dinos"]
    info = media.MediaInfo(tmp_path / "c2.json").probe(clip)
    assert abs(info["duration"] - nextup.SECONDS) <= 1 and info["vcodec"] == "h264" and info["acodec"] == "aac"
    mtime = clip.stat().st_mtime_ns
    assert maker.make("dibujos/dinos") == clip and clip.stat().st_mtime_ns == mtime  # nothing changed: kept
    assert new == ["dibujos/dinos"]

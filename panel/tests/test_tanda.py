import json
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import login
from trexbites_panel import channels, migrate, tanda

REPO = Path(__file__).resolve().parents[2]


def conf_of(env, name="trex_tv.json"):
    return json.loads((env["fs42"] / "confs" / name).read_text())["station_conf"]


@pytest.fixture
def break_env(env, tmp_path):
    """The shared break with T-Rex Bites' music and one ready-made commercial."""
    assets = tmp_path / "assets"
    (assets / "musica").mkdir(parents=True)
    (assets / "comerciales").mkdir()
    (assets / "comerciales" / "manos_limpias.mp4").write_bytes(b"master")
    (assets / "comerciales" / "manos_limpias.json").write_text(json.dumps({"title": "Manos limpias", "seconds": 12}))
    t = tanda.Tanda(env["fs42"], assets, tmp_path / "state", lambda: [])
    env["module"].app.state.tanda = t
    env["tanda"] = t
    return env


def test_commercials_page(break_env):
    c = break_env["client"]
    login(c)
    c.put("/api/channels/Mi canal", json={"long_name": "Mi canal", "number": 3,
                                          "ads": {"enabled": True, "strategy": "end", "duration": 60}})
    r = c.get("/api/tanda").json()
    assert r["channels"] == ["Mi canal"]
    assert r["ready"] == {"enabled": True, "items": [
        {"file": "manos_limpias.mp4", "title": "Manos limpias", "seconds": 12, "about": None}]}
    assert r["music"]["custom"] is False and r["music"]["name"] == "Música de T-Rex Bites"
    assert r["folder"]["tag"] == "_tanda"

    # uploads go to the shared folder and rebuild every channel with breaks
    break_env["rebuilds"].clear()
    up = c.post("/api/upload", data={"channel": "", "tag": "_tanda"},
                files={"file": ("cepillate.mp4", b"x", "video/mp4")})
    assert up.status_code == 200, up.text
    folder = break_env["fs42"] / "catalog" / "biblioteca" / "_tanda"
    assert (folder / "cepillate.mp4").exists() and not (folder / "_ident_trexbites.mp4").exists()
    assert ("Mi canal", False) in break_env["rebuilds"]
    assert [v["name"] for v in c.get("/api/tanda").json()["folder"]["videos"]] == ["cepillate.mp4"]
    # the folder is not a library category
    assert "_tanda" not in [f["tag"] for f in c.get("/api/channels").json()["library"]["folders"]]


def test_ready_made_on_and_off(break_env):
    c = break_env["client"]
    login(c)
    t = break_env["tanda"]
    t.ready_on.mkdir(parents=True)
    (t.ready_on / "manos_limpias.mp4").write_bytes(b"made")
    r = c.put("/api/tanda/ready", json={"enabled": False}).json()
    assert r["ready"]["enabled"] is False
    assert not t.ready_on.exists() and (t.ready_off / "manos_limpias.mp4").exists()
    # nothing of their own: the break still has a video for FieldStation42
    assert (t.folder / "_ident_trexbites.mp4").exists()
    r = c.put("/api/tanda/ready", json={"enabled": True}).json()
    assert r["ready"]["enabled"] is True and (t.ready_on / "manos_limpias.mp4").exists()
    assert not (t.folder / "_ident_trexbites.mp4").exists()


def test_music_upload_and_reset(break_env, monkeypatch):
    c = break_env["client"]
    login(c)
    t = break_env["tanda"]
    synced = []
    monkeypatch.setattr(t, "sync_later", lambda force=False: synced.append(force))
    bad = c.post("/api/tanda/music", files={"file": ("cancion.exe", b"x", "application/x")})
    assert bad.status_code == 400
    r = c.post("/api/tanda/music", files={"file": ("Dinos bailando.mp3", b"ID3", "audio/mpeg")})
    assert r.status_code == 200, r.text
    assert r.json()["music"]["custom"] is True and r.json()["music"]["name"] == "Dinos bailando"
    assert t.custom_music().read_bytes() == b"ID3" and synced == [True]
    r = c.delete("/api/tanda/music").json()
    assert r["music"]["custom"] is False and t.custom_music() is None


def test_old_channel_commercials_move_to_the_shared_break(env):
    confs, fs42 = env["fs42"] / "confs", env["fs42"]
    path = confs / "trex_tv.json"
    data = json.loads(path.read_text())
    conf = data["station_conf"]
    conf.update({"commercial_free": False, "commercial_dir": f"{channels.channel_dir(conf)}/comerciales"})
    path.write_text(json.dumps(data))
    old = channels.library.root(fs42) / channels.channel_dir(conf) / "comerciales"
    (old / "prime").mkdir(parents=True)
    (old / "juguete.mp4").write_bytes(b"a")
    (old / "prime" / "noche.mp4").write_bytes(b"b")
    (old / "_ident_trexbites.mp4").write_bytes(b"ident")
    assert migrate.share_commercials(confs, fs42) == 1
    shared = channels.tanda_folder(fs42)
    assert (shared / "juguete.mp4").exists() and (shared / "prime" / "noche.mp4").exists()
    assert not (shared / "_ident_trexbites.mp4").exists()
    assert conf_of(env)["commercial_dir"] == "_tanda"
    assert migrate.share_commercials(confs, fs42) == 0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_music_goes_under_the_commercials_and_cortinillas(tmp_path):
    media = REPO / "system" / "media"
    assets = tmp_path / "media"
    shutil.copytree(media / "musica", assets / "musica")
    shutil.copytree(media / "comerciales", assets / "comerciales")
    shutil.copy(media / "ya_volvemos.png", assets / "ya_volvemos.png")
    bumps = tmp_path / "bumps"
    (bumps / "pre").mkdir(parents=True)
    (bumps / "pre" / "mio.mp4").write_bytes(b"theirs")  # the person's own cortinilla stays
    changed = []
    t = tanda.Tanda(tmp_path / "fs42", assets, tmp_path / "state", lambda: [bumps], on_change=lambda: changed.append(1))
    (tmp_path / "state").mkdir()
    song = tmp_path / "song.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:d=4", str(song)], check=True)
    t.set_music(song.read_bytes(), "song.mp3")
    assert t.sync() is True and t.error is None and changed == [1]
    made = t.ready_on / "manos_limpias.mp4"
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(made)],
                         capture_output=True, text=True).stdout
    assert abs(float(out) - 12) < 0.2
    assert (tmp_path / "state" / "_ya_volvemos_trexbites.mp4").exists()
    assert sorted(p.name for p in (bumps / "pre").iterdir()) == ["mio.mp4"]
    assert t.sync() is False  # nothing changed since

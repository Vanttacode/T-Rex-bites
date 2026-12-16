"""T-Rex Estudio publishes a week the TVs accept as is."""

import json
import sys
from pathlib import Path

from trexbites_panel import tvfeed

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "estudio"))
import trex_estudio as estudio  # noqa: E402


def test_published_week_is_accepted_by_the_tv(tmp_path, monkeypatch):
    monkeypatch.setattr(estudio, "HOME", tmp_path / "home")
    monkeypatch.setattr(estudio, "CONFIG", tmp_path / "home" / "config.json")
    monkeypatch.setattr(estudio, "HASHES", tmp_path / "home" / "huellas.json")
    videos = tmp_path / "videos"
    (videos / "comerciales").mkdir(parents=True)
    (videos / "miniserie-dinos").mkdir()
    (videos / "Mal Nombre").mkdir()
    (videos / "comerciales" / "Promo Navidad.mp4").write_bytes(b"x" * 500)
    (videos / "miniserie-dinos" / "ep01.mp4").write_bytes(b"y" * 300)
    estudio.store(estudio.CONFIG, {"carpeta": str(videos)})
    progs = {p["tag"]: p for p in estudio.programs()["programas"]}
    assert progs["comerciales"]["valido"] and not progs["Mal Nombre"]["valido"]
    grid = estudio.check_grid({"monday": [{"start": 7, "end": 12, "tags": ["comerciales", "miniserie-dinos"]},
                                          {"start": 20, "kind": "signoff"}]})
    feed, files = estudio.build_feed(grid, "Vanttacode/T-Rex-bites")
    parsed = tvfeed.parse(json.loads(json.dumps(feed)))
    assert {v["file"] for v in parsed["videos"]} == {"Promo_Navidad.mp4", "ep01.mp4"}
    assert parsed["videos"][0]["url"].endswith("/releases/download/trexbites-tv/comerciales--Promo_Navidad.mp4")
    assert set(files) == {"comerciales--Promo_Navidad.mp4", "miniserie-dinos--ep01.mp4"}
    assert parsed["week"]["monday"][0]["tags"] == ["_trexbitestv/comerciales", "_trexbitestv/miniserie-dinos"]

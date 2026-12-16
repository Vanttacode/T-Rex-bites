"""T-REX BITES TV (programmed by T-Rex Bites, updated weekly) and the parents' 2 channels."""

import asyncio
import json
import shutil

from conftest import DEFAULT_CONFS, login
from trexbites_panel import channels, migrate, tvfeed


def _add_managed(env):
    migrate.add_trexbites_tv(env["fs42"] / "confs")
    return channels.find_managed(channels.load_stations(env["fs42"] / "confs"))


def test_new_tv_gets_trexbites_tv_on_3_and_two_parent_channels(tmp_path):
    confs = tmp_path / "confs"
    shutil.copytree(DEFAULT_CONFS, confs)
    assert migrate.add_trexbites_tv(confs) is True
    assert migrate.add_trexbites_tv(confs) is False  # only once
    stations = channels.load_stations(confs)
    assert [(s["channel_number"], s["network_name"]) for s in stations] == [
        (3, "T-REX BITES TV"), (5, "Mi canal"), (7, "Dino Loop")]
    managed = stations[0]
    assert channels.is_managed(managed)
    assert channels.schedule_tags(managed) == ["_trexbitestv/inicio"]
    assert len(channels.user_channels(stations)) == 2


def test_older_tv_keeps_its_channels_and_gets_the_next_free_number(env):
    managed = _add_managed(env)
    assert managed["channel_number"] == 4  # 3 and 5 belong to the family's channels


def test_parents_cannot_edit_trexbites_tv(env):
    c = env["client"]
    login(c)
    _add_managed(env)
    name = "T-REX BITES TV"
    chans = {ch["name"]: ch for ch in c.get("/api/channels").json()["channels"]}
    assert chans[name]["managed"] is True and chans[name]["folders"] == []
    assert chans["Mi canal"]["managed"] is False
    assert c.put(f"/api/channels/{name}", json={"long_name": "Otro", "number": 9}).status_code == 403
    assert c.put(f"/api/channels/{name}/schedule", json={"blocks": {}}).status_code == 403
    assert c.delete(f"/api/channels/{name}").status_code == 403
    assert c.delete(f"/api/channels/{name}/logo").status_code == 403
    r = c.post(f"/api/channels/{name}/duplicate", json={"long_name": "Copia", "number": 9})
    assert r.status_code == 403 and "cada semana" in r.json()["detail"]


def test_two_channels_of_their_own(env):
    c = env["client"]
    login(c)
    _add_managed(env)
    (env["fs42"].parent / "trexbites.conf").write_text("")  # the standard level
    new = {"long_name": "Otro", "number": 9, "kind": "schedule", "tags": ["dibujos"]}
    r = c.post("/api/channels", json=new)
    assert r.status_code == 400 and "2 canales" in r.json()["detail"]
    assert c.post("/api/channels/Mi canal/duplicate", json={"long_name": "X", "number": 9}).status_code == 400
    # deleting one makes room for another
    assert c.delete("/api/channels/Dino Loop").status_code == 200
    assert c.post("/api/channels", json=new).status_code == 200
    # Pro levels: more channels
    (env["fs42"].parent / "trexbites.conf").write_text('TREX_CANALES="4"\n')
    assert c.get("/api/trexbites-tv").json()["limit"] == 4
    assert c.post("/api/channels", json={**new, "long_name": "Tercero", "number": 11}).status_code == 200


def _feed(version, videos, tags=("dibujos",)):
    block = {"start": 7, "end": 20, "tags": list(tags)}
    return {"version": version, "videos": videos,
            "week": {d: [block, {"start": 20, "kind": "signoff"}] for d in channels.DAYS}}


def _video(tag, name, data):
    import hashlib
    return {"tag": tag, "file": name, "url": f"https://example.test/{name}",
            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}, data


def test_weekly_sync(env, tmp_path):
    app_ = env["module"].app
    v1, d1 = _video("dibujos", "ep1.mp4", b"uno")
    v2, d2 = _video("dibujos", "ep2.mp4", b"dos!")
    blobs = {v1["url"]: d1, v2["url"]: d2}
    published = {"feed": _feed("2026-W51", [v1, v2])}
    downloads = []

    async def fetch(url):
        return published["feed"]

    async def download(url, dest, sha):
        downloads.append(dest.name)
        dest.write_bytes(blobs[url])

    feed = tvfeed.TVFeed(env["fs42"], tmp_path / "tv.json", "https://example.test/programacion.json",
                         fetch=fetch, download=download)
    save = lambda week, tags: env["module"].save_trexbites_tv(app_, week, tags)  # noqa: E731
    msg = asyncio.run(feed.sync(save))
    assert "2026-W51" in msg and downloads == ["ep1.mp4", "ep2.mp4"]
    managed = channels.find_managed(channels.load_stations(env["fs42"] / "confs"))
    assert managed and channels.schedule_tags(managed) == ["_trexbitestv/dibujos"]
    root = tvfeed.content_root(env["fs42"])
    assert (root / "dibujos" / "ep1.mp4").read_bytes() == b"uno"

    # same week again: nothing to download, the channel isn't touched
    calls = len(env["stations"].calls)
    assert "al día" in asyncio.run(feed.sync(save))
    assert downloads == ["ep1.mp4", "ep2.mp4"] and len(env["stations"].calls) == calls

    # next week: only the new video comes down, the old one goes away
    v3, d3 = _video("educativo", "abc.mp4", b"tres")
    blobs[v3["url"]] = d3
    published["feed"] = _feed("2026-W52", [v2, v3], tags=("dibujos", "educativo"))
    asyncio.run(feed.sync(save))
    assert downloads[-1] == "abc.mp4" and len(downloads) == 3
    assert not (root / "dibujos" / "ep1.mp4").exists() and (root / "educativo" / "abc.mp4").exists()
    assert feed.state()["version"] == "2026-W52"
    # the family's library never shows T-REX BITES TV's folders
    login(env["client"])
    tags = [t["tag"] for t in env["client"].get("/api/library").json().get("categories", [])]
    assert "_trexbitestv" not in tags


def test_bad_feeds_are_refused(env, tmp_path):
    async def fetch(url):
        return {"version": "x", "videos": [{"tag": "../etc", "file": "a.mp4", "url": "https://e/a",
                                            "sha256": "0" * 64, "size": 1}], "week": {}}

    feed = tvfeed.TVFeed(env["fs42"], tmp_path / "tv.json", "https://e/p.json", fetch=fetch)
    msg = asyncio.run(feed.sync(lambda week, tags: None))
    assert "inválido" in msg and feed.state()["status"] == "error"

    async def nothing(url):
        return None

    feed._fetch = nothing
    assert "Todavía no hay" in asyncio.run(feed.sync(lambda week, tags: None))


def test_feed_url_and_limit_from_conf(tmp_path):
    conf = tmp_path / "trexbites.conf"
    conf.write_text('TREX_REPO="otra/repo"\n')
    assert tvfeed.feed_url(conf, "x/y") == "https://github.com/otra/repo/releases/download/trexbites-tv/programacion.json"
    conf.write_text('TREX_TV_FEED="https://cdn.example/tv.json"\nTREX_CANALES="6"\n')
    assert tvfeed.feed_url(conf, "x/y") == "https://cdn.example/tv.json"
    assert tvfeed.channel_limit(conf) == 6
    assert tvfeed.channel_limit(tmp_path / "missing") == 2
    json.dumps(tvfeed.parse(_feed("w", [_video("dibujos", "a.mp4", b"a")[0]])))

"""Version 1.0: TV options, kids' remote, timer, limit, messages, now/next,
diagnostics, uploads in pieces, rename/reorder, special days, templates, backups."""

import asyncio
import datetime as dt
import json
import sqlite3

from conftest import login


def lib(env, *parts):
    return env["fs42"].joinpath("catalog", "biblioteca", *parts)


def conf_file(env, name):
    for path in (env["fs42"] / "confs").glob("*.json"):
        data = json.loads(path.read_text())
        if data.get("station_conf", {}).get("network_name") == name:
            return data["station_conf"]
    raise AssertionError(name)


def test_tv_settings_screen_volume_limit(env):
    c = env["client"]
    login(c)
    r = c.put("/api/tv-settings", json={"display": "mirror", "volume_start": 40, "volume_max": 70,
                                        "daily_limit": 120, "convert_when": "always"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert (data["display"], data["volume_max"], data["daily_limit"]) == ("mirror", 70, 120)
    tv_env = (env["fs42"].parent / "state" / "tv.env").read_text()
    assert "TREX_DISPLAY=mirror" in tv_env and "TREX_VOLUME_MAX=70" in tv_env
    assert c.put("/api/tv-settings", json={"volume_start": 90}).status_code == 400  # above the max
    assert c.put("/api/tv-settings", json={"display": "proyector"}).status_code == 400


def test_kids_remote(env):
    c = env["client"]
    from fastapi.testclient import TestClient
    kid = TestClient(env["module"].app)
    assert kid.get("/api/remote-session").json()["role"] is None
    login(c)
    assert c.put("/api/tv-settings", json={"remote_access": "kids"}).status_code == 400  # needs a PIN
    assert c.put("/api/tv-settings", json={"remote_access": "kids", "kids_pin": "1234"}).status_code == 400  # = parents
    assert c.put("/api/tv-settings", json={"remote_access": "kids", "kids_pin": "5555"}).status_code == 200
    assert c.get("/api/tv-settings").json()["kids_pin"] == ""  # never sent back
    assert kid.post("/api/remote-login", json={"pin": "0000"}).status_code == 401
    r = kid.post("/api/remote-login", json={"pin": "5555"})
    assert r.json()["role"] == "kids"
    assert kid.get("/api/remote-channels").status_code == 200
    assert kid.get("/api/channels").status_code == 401      # not the panel
    assert kid.post("/api/power", json={"mode": "off"}).status_code == 401
    # a parent turns it off: kids' cookies stop working when the PIN changes
    c.put("/api/tv-settings", json={"remote_access": "kids", "kids_pin": "6666"})
    assert kid.get("/api/remote-channels").status_code == 401
    c.put("/api/tv-settings", json={"remote_access": "open"})
    assert kid.get("/api/remote-channels").status_code == 200
    assert kid.get("/api/remote-session").json()["role"] == "open"


def test_sleep_timer_turns_off(env):
    c = env["client"]
    login(c)
    r = c.post("/api/sleep-timer", json={"minutes": 30})
    assert r.json()["power"]["timer"] is not None
    module = env["module"]
    later = dt.datetime.now() + dt.timedelta(minutes=31)
    power = asyncio.run(module.apply_power(module.app, later))
    assert (power["state"], power["reason"]) == ("off", "manual")
    assert c.post("/api/sleep-timer", json={"minutes": 999}).status_code == 400


def test_daily_limit(env):
    c = env["client"]
    login(c)
    c.put("/api/tv-settings", json={"daily_limit": 2})
    module = env["module"]
    # the "extra hour" counts from the real clock, so the test uses it too
    now = dt.datetime.now()
    for _ in range(3):
        module.app.state.history.record_minute(now, {"status": "playing", "network_name": "Mi canal",
                                                     "channel_number": 3, "title": "x"})
    power = asyncio.run(module.apply_power(module.app, now))
    assert (power["state"], power["reason"]) == ("off", "limit")
    c.post("/api/power", json={"mode": "on"})  # one extra hour from a parent
    assert asyncio.run(module.apply_power(module.app, now))["state"] == "on"


def test_message_needs_the_tv(env):
    c = env["client"]
    login(c)
    assert c.post("/api/message", json={"text": "   "}).status_code == 400
    assert c.post("/api/message", json={"text": "¡A comer!"}).status_code == 502  # no player in tests


def _db_with_blocks(fs42, station, blocks):
    (fs42 / "runtime").mkdir(exist_ok=True)
    con = sqlite3.connect(fs42 / "runtime" / "fs42_fluid.db")
    con.execute("CREATE TABLE IF NOT EXISTS liquid_blocks (id INTEGER PRIMARY KEY, station TEXT, liquid_type TEXT, "
                "start_time TIMESTAMP, end_time TIMESTAMP, break_strategy TEXT, title TEXT, sequence_key TEXT, "
                "break_info TEXT, content_json TEXT, plan_json TEXT)")
    for start, end, title in blocks:
        con.execute("INSERT INTO liquid_blocks (station, liquid_type, start_time, end_time, break_strategy, title, "
                    "content_json, plan_json) VALUES (?,?,?,?,?,?,?,?)",
                    (station, "LiquidBlock", str(start), str(end), "end", title, "[]", "[]"))
    con.commit()
    con.close()


def test_now_next(env):
    now = dt.datetime.now().replace(microsecond=0)
    _db_with_blocks(env["fs42"], "Mi canal", [(now - dt.timedelta(minutes=10), now + dt.timedelta(minutes=20), "Bluey"),
                                              (now + dt.timedelta(minutes=20), now + dt.timedelta(minutes=50), "Peppa")])
    c = env["client"]
    login(c)
    chans = {x["name"]: x for x in c.get("/api/now-next").json()["channels"]}
    assert chans["Mi canal"]["now"]["title"] == "Bluey" and chans["Mi canal"]["next"]["title"] == "Peppa"
    assert chans["Dino Loop"]["now"] is None


def test_diagnostics_and_repair(env):
    c = env["client"]
    login(c)
    d = c.get("/api/diagnostics").json()
    assert d["engine"]["online"] is False
    assert {ch["name"] for ch in d["channels"]} == {"Mi canal", "Dino Loop"}
    assert d["channels"][0]["problem"]  # no schedule built in tests
    r = c.post("/api/repair")
    assert r.json()["channels"] == 2
    assert sorted(env["rebuilds"]) == [("Dino Loop", True), ("Mi canal", True)]
    report = c.get("/api/diagnostics/report")
    assert report.status_code == 200 and "Informe de T-Rex Bites" in report.text


def test_upload_in_pieces_survives_a_cut(env):
    c = env["client"]
    login(c)
    data = b"0123456789" * 100
    start = {"tag": "dibujos", "name": "Grande.mp4", "size": len(data), "fingerprint": "Grande.mp4|1000|1"}
    up = c.post("/api/upload/start", json=start).json()
    assert up["offset"] == 0
    c.put(f"/api/upload/{up['id']}?offset=0", content=data[:400])
    # the WiFi dropped: picking the same file again continues at 400
    again = c.post("/api/upload/start", json=start).json()
    assert again == {"id": up["id"], "offset": 400}
    wrong = c.put(f"/api/upload/{up['id']}?offset=0", content=data[:10])
    assert wrong.status_code == 409 and wrong.json()["offset"] == 400
    assert c.post(f"/api/upload/{up['id']}/finish").status_code == 409  # not complete yet
    assert c.put(f"/api/upload/{up['id']}?offset=400", content=data[400:]).json()["offset"] == len(data)
    done = c.post(f"/api/upload/{up['id']}/finish").json()
    assert done["name"] == "Grande.mp4"
    assert lib(env, "dibujos", "Grande.mp4").read_bytes() == data
    assert c.put("/api/upload/../../x?offset=0", content=b"x").status_code in (404, 405)
    bad = c.post("/api/upload/start", json={**start, "tag": "canales"})
    assert bad.status_code == 404


def test_rename_and_reorder(env):
    c = env["client"]
    login(c)
    for n in ("Bluey cap 3.mp4", "1 - Bluey cap 1.mp4", "Bluey cap 2.mp4"):
        c.post("/api/upload", data={"tag": "dibujos"}, files={"file": (n, b"x" + n.encode(), "video/mp4")})
    r = c.post("/api/library/rename", json={"tag": "dibujos", "name": "Bluey cap 3.mp4", "new_name": "La piscina"})
    assert r.json()["name"] == "La piscina.mp4"
    assert c.post("/api/library/rename", json={"tag": "dibujos", "name": "La piscina.mp4",
                                               "new_name": "Bluey cap 2"}).status_code == 409
    r = c.post("/api/library/reorder", json={"tag": "dibujos",
                                             "names": ["1 - Bluey cap 1.mp4", "Bluey cap 2.mp4", "La piscina.mp4"]})
    assert r.json()["names"] == ["01 - Bluey cap 1.mp4", "02 - Bluey cap 2.mp4", "03 - La piscina.mp4"]
    assert lib(env, "dibujos", "03 - La piscina.mp4").exists()


def test_special_days_and_templates(env):
    c = env["client"]
    login(c)
    r = c.put("/api/channels/Mi canal/specials", json={"specials": [
        {"label": "Navidad", "from": "12-24", "to": "12-26", "like": "sunday"}]})
    assert r.status_code == 200, r.text
    conf = conf_file(env, "Mi canal")
    assert conf["week_overrides"]["December 24 - December 26"]["monday"] == conf["sunday"]
    assert c.put("/api/channels/Mi canal/specials", json={"specials": [
        {"label": "Mal", "from": "13-40", "like": "sunday"}]}).status_code == 400
    # the overrides follow later schedule changes
    week = [ch for ch in c.get("/api/channels").json()["channels"] if ch["name"] == "Mi canal"][0]["blocks"]
    week["sunday"] = [{"start": 9, "end": 10, "kind": "show", "tags": ["peliculas"]}]
    c.put("/api/channels/Mi canal/schedule", json={"blocks": week})
    assert conf_file(env, "Mi canal")["week_overrides"]["December 24 - December 26"]["friday"]["9"]["tags"] == "peliculas"
    r = c.put("/api/channels/Mi canal/templates", json={"templates": {"Vacaciones": week}})
    assert r.status_code == 200
    assert c.get("/api/channels/Mi canal/templates").json()["templates"]["Vacaciones"]["sunday"][0]["start"] == 9
    bad = {"Mala": {"monday": [{"start": 9, "end": 10, "kind": "show", "tags": ["nope"]}]}}
    assert c.put("/api/channels/Mi canal/templates", json={"templates": bad}).status_code == 400


def test_weekly_auto_backup(env):
    module = env["module"]
    now = dt.datetime.now()
    first = module.auto_backup(module.app, now)
    assert first and first.exists()
    assert module.auto_backup(module.app, now + dt.timedelta(days=1)) is None  # only once a week
    assert module.auto_backup(module.app, now + dt.timedelta(days=7)) is not None
    c = env["client"]
    login(c)
    names = [b["name"] for b in c.get("/api/backups").json()["backups"]]
    assert first.name in names
    assert c.get(f"/api/backups/{first.name}").status_code == 200
    assert c.get("/api/backups/..%2F..%2Fetc").status_code == 404


def test_tag_of_path(env):
    module = env["module"]
    base = lib(env)
    assert module.tag_of_path(base / "dibujos" / "x.mp4") == "dibujos"
    assert module.tag_of_path(base / "dibujos" / "bluey" / "morning" / "x.mp4") == "dibujos/bluey"
    assert module.tag_of_path(base / "canales" / "trextv" / "comerciales" / "x.mp4") is None

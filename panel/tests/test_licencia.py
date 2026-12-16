"""Activation: a T-Rex Bites only plays with a license signed for that box."""

import asyncio
import base64
import datetime as dt
import hashlib
import json

from conftest import login
from trexbites_panel import activacion, licencia
from trexbites_panel.licencia import _G, _L, _P, _mul

SEED = b"t-rex-bites-test-key-0123456789!"


def _compress(point):
    x, y, z, _ = point
    zi = pow(z, _P - 2, _P)
    x, y = x * zi % _P, y * zi % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _keys(seed=SEED):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:], _compress(_mul(a, _G))


def sign(message, seed=SEED):
    a, prefix, public = _keys(seed)
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(), "little") % _L
    big_r = _compress(_mul(r, _G))
    k = int.from_bytes(hashlib.sha512(big_r + public + message).digest(), "little") % _L
    return big_r + ((r + k * a) % _L).to_bytes(32, "little")


PUBLIC = _keys()[2]
HW = licencia.hardware_ids(["aa:bb:cc:dd:ee:01"])


def make_license(hw=HW, seed=SEED, **extra):
    datos = json.dumps({"v": 1, "serial": "TRX-0001", "hw": hw, "canales": 2, "nivel": "normal", **extra},
                       separators=(",", ":"))
    return {"datos": datos, "firma": base64.b64encode(sign(datos.encode(), seed)).decode()}


def test_signature_check_matches_rfc8032():
    # RFC 8032, test 1 (empty message)
    pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    assert licencia.verify(pub, b"", sig)
    assert not licencia.verify(pub, b"x", sig)


def test_license_only_for_this_box_and_untouched():
    lic = make_license(canales=4)
    assert licencia.parse(lic, HW, PUBLIC)["canales"] == 4
    # a copied disk on other hardware
    assert licencia.parse(lic, licencia.hardware_ids(["11:22:33:44:55:66"]), PUBLIC) is None
    # someone edits the channels
    tampered = dict(lic, datos=lic["datos"].replace('"canales":4', '"canales":9'))
    assert licencia.parse(tampered, HW, PUBLIC) is None
    # signed by someone else
    assert licencia.parse(make_license(seed=b"x" * 32), HW, PUBLIC) is None
    # the real T-Rex Bites key does not accept the test key's licenses
    assert licencia.parse(lic, HW) is None


def test_status_activated_grace_and_not_activated(tmp_path):
    lic_file, grace_file = tmp_path / "licencia.json", tmp_path / "gracia.json"
    st = lambda today=None: licencia.status(HW, today, lic_file, grace_file, PUBLIC)  # noqa: E731
    info = st()
    assert info["estado"] == "sin_activar"
    assert len(info["codigo"]) == 9 and info["codigo"][4] == "-"
    assert info["codigo"] == licencia.code_for(HW)  # always the same code for the same box
    # a box sold before activation existed: keeps playing for a while
    licencia.start_grace(dt.date(2027, 1, 1), grace_file, HW)
    assert st(dt.date(2027, 1, 20))["estado"] == "gracia"
    assert st(dt.date(2027, 6, 1))["estado"] == "sin_activar"
    licencia.save(make_license(canales=4, nivel="pro"), lic_file)
    info = st(dt.date(2027, 6, 1))
    assert (info["estado"], info["serial"], info["canales"], info["nivel"]) == ("activa", "TRX-0001", 4, "pro")


def _activation(tmp_path, answers, calls):
    async def post(path, body):
        calls.append((path, body))
        return answers[path]
    return activacion.Activation("https://example.test", "1.3.0", tmp_path / "licencia.json",
                                 tmp_path / "gracia.json", tmp_path / "activacion.json",
                                 post=post, hw=HW, public_key=PUBLIC)


def test_box_activates_itself_and_a_cancelled_license_stops_it(tmp_path):
    calls = []
    answers = {"/api/tele/pedir": {"estado": "pendiente"}}
    act = _activation(tmp_path, answers, calls)
    assert asyncio.run(act.tick()) is None
    assert calls[0][1]["codigo"] == licencia.code_for(HW) and calls[0][1]["hw"] == HW
    assert asyncio.run(act.tick()) is None and len(calls) == 1  # not again right away
    # T-Rex Bites activates it in T-Rex Estudio; a fake license is refused
    answers["/api/tele/pedir"] = {"estado": "activa", "licencia": make_license(seed=b"y" * 32)}
    act.ask_soon()
    assert asyncio.run(act.tick()) is None
    answers["/api/tele/pedir"] = {"estado": "activa", "licencia": make_license()}
    act.ask_soon()
    assert asyncio.run(act.tick()) == "activada"
    assert act.status()["estado"] == "activa"
    # nightly check: a Pro level arrives
    answers["/api/tele/estado"] = {"estado": "activa", "licencia": make_license(canales=5, nivel="pro")}
    assert asyncio.run(act.tick(dt.datetime(2027, 1, 2, 2, 0))) is None
    assert act.status()["canales"] == 5
    assert asyncio.run(act.tick(dt.datetime(2027, 1, 2, 3, 0))) is None  # once a night
    # cancelled
    answers["/api/tele/estado"] = {"estado": "anulada"}
    assert asyncio.run(act.tick(dt.datetime(2027, 1, 3, 2, 0))) == "anulada"
    assert act.status()["estado"] == "sin_activar"
    assert not (tmp_path / "licencia.json").exists()


def test_offline_box_keeps_working(tmp_path):
    async def post(path, body):
        raise OSError("sin internet")
    act = activacion.Activation("https://example.test", "1.3.0", tmp_path / "licencia.json",
                                tmp_path / "gracia.json", tmp_path / "activacion.json",
                                post=post, hw=HW, public_key=PUBLIC)
    licencia.save(make_license(), tmp_path / "licencia.json")
    assert asyncio.run(act.tick(dt.datetime(2027, 1, 2, 2, 0))) is None
    assert act.status()["estado"] == "activa"
    assert act.public()["conectada"] is False


def test_panel_without_activation_only_answers_login_wifi_and_activation(env, tmp_path, monkeypatch):
    from trexbites_panel import core
    app = env["module"].app
    calls = []
    app.state.activation = _activation(tmp_path, {"/api/tele/pedir": {"estado": "pendiente"}}, calls)
    monkeypatch.setattr(core, "LICENSE_BACKEND", "http")
    client = env["client"]
    session = client.get("/api/session").json()
    assert session["activacion"]["estado"] == "sin_activar"
    login(client)
    r = client.get("/api/channels")
    assert r.status_code == 403 and r.json()["activacion"]["codigo"] == licencia.code_for(HW)
    assert client.post("/api/remote/next").status_code == 403
    assert client.get("/api/licencia").json()["estado"] == "sin_activar"
    assert client.post("/api/licencia/revisar").status_code == 200 and calls
    # the TV shows the activation screen
    power = asyncio.run(core.apply_power(app))
    assert power["state"] == "activate"
    licencia.save(make_license(canales=3), tmp_path / "licencia.json")
    assert client.get("/api/channels").status_code == 200
    assert core.channel_limit() == 3
    assert asyncio.run(core.apply_power(app))["state"] == "on"

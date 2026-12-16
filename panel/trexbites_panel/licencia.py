#!/usr/bin/env python3
"""Activation: a T-Rex Bites only plays with a license made for that box.

The license is signed by the T-Rex Bites server (Ed25519) and names the box's
network cards, so a copied disk or USB stick on other hardware is not
activated. Checking it needs no internet: the TV works offline once activated.

    licencia.json   {"datos": "<json>", "firma": "<base64>"}
    datos           {"v":1, "serial":"TRX-…", "hw":[…], "canales":2, "nivel":"normal", "emitida":"…"}

Standard library only: fs42.service runs `python3 licencia.py --check` before
starting the player (exit 0 = activated).
"""

import base64
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

PUBLIC_KEY = bytes.fromhex("d031d62268ce20858011c8f7051db61b521d3f353186c508e36306a7eacfa6e1")
STATE_DIR = Path(os.environ.get("TREXBITES_STATE_DIR", "/var/lib/trexbites"))
LICENSE_FILE = Path(os.environ.get("TREXBITES_LICENCIA_FILE", str(STATE_DIR / "licencia.json")))
# boxes sold before activation existed keep playing while they activate themselves
GRACE_FILE = Path(os.environ.get("TREXBITES_LICENCIA_GRACIA", str(STATE_DIR / "licencia-gracia.json")))
GRACE_DAYS = 60
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # no I, L, O, U: easy to read aloud
DEFAULT_CHANNELS = 2

# ---------- Ed25519 signature check (RFC 8032) ----------

_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _add(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    A = (y1 - x1) * (y2 - x2) % _P
    B = (y1 + x1) * (y2 + x2) % _P
    C = 2 * t1 * t2 * _D % _P
    D = 2 * z1 * z2 % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mul(s, point):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _add(q, point)
        point = _add(point, point)
        s >>= 1
    return q


def _same(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _x_from_y(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _I % _P
    if (x * x - x2) % _P:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


def _point(raw):
    y = int.from_bytes(raw, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    x = _x_from_y(y, sign)
    return None if x is None else (x, y, 1, x * y % _P)


_GY = 4 * pow(5, _P - 2, _P) % _P
_GX = _x_from_y(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def verify(public_key, message, signature):
    if len(public_key) != 32 or len(signature) != 64:
        return False
    a, r = _point(public_key), _point(signature[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= _L:
        return False
    h = int.from_bytes(hashlib.sha512(signature[:32] + public_key + message).digest(), "little") % _L
    return _same(_mul(s, _G), _add(r, _mul(h, a)))


# ---------- this box ----------

def _physical_macs(net=Path("/sys/class/net")):
    """Factory addresses of the real network cards (not the ones WiFi scans make up)."""
    macs = set()
    try:
        out = subprocess.run(["ip", "-j", "-d", "link", "show"], capture_output=True, text=True, timeout=5)
        links = {l["ifname"]: l for l in json.loads(out.stdout or "[]")}
    except (OSError, ValueError, subprocess.SubprocessError):
        links = {}
    try:
        names = sorted(p.name for p in net.iterdir())
    except OSError:
        names = []
    for name in names:
        if not (net / name / "device").exists():
            continue  # loopback, bridges, VPNs…
        mac = links.get(name, {}).get("permaddr") or links.get(name, {}).get("address")
        if not mac:
            try:
                mac = (net / name / "address").read_text().strip()
            except OSError:
                continue
        mac = mac.lower()
        if mac and mac != "00:00:00:00:00:00":
            macs.add(mac)
    return sorted(macs)


def hardware_ids(macs=None):
    macs = _physical_macs() if macs is None else macs
    return sorted(hashlib.sha256(f"trexbites:{m.lower()}".encode()).hexdigest()[:20] for m in macs)


def code_for(hw):
    """The code the TV shows to be activated, e.g. 7KQ2-9XMA."""
    if not hw:
        return ""
    n = int.from_bytes(hashlib.sha256(("codigo:" + hw[0]).encode()).digest()[:5], "big")
    chars = "".join(CODE_ALPHABET[(n >> (5 * i)) & 31] for i in range(8))
    return f"{chars[:4]}-{chars[4:]}"


# ---------- the license file ----------

def parse(license_obj, hw, public_key=PUBLIC_KEY):
    """The license's data when it is signed by T-Rex Bites and made for this box; else None."""
    try:
        datos, firma = license_obj["datos"], base64.b64decode(license_obj["firma"], validate=True)
        if not isinstance(datos, str) or not verify(public_key, datos.encode(), firma):
            return None
        data = json.loads(datos)
    except (KeyError, TypeError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("serial") or not set(data.get("hw") or []) & set(hw):
        return None
    return data


def _read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def save(license_obj, path=LICENSE_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(license_obj))
    os.replace(tmp, path)


def remove(path=LICENSE_FILE):
    path.unlink(missing_ok=True)


def status(hw=None, today=None, license_file=LICENSE_FILE, grace_file=GRACE_FILE, public_key=PUBLIC_KEY):
    """{"estado": "activa" | "gracia" | "sin_activar", "codigo", "serial", "canales", "nivel", …}"""
    hw = hardware_ids() if hw is None else hw
    today = today or dt.date.today()
    info = {"estado": "sin_activar", "codigo": code_for(hw), "hw": hw, "serial": None,
            "canales": DEFAULT_CHANNELS, "nivel": "normal"}
    lic = _read_json(license_file)
    data = parse(lic, hw, public_key) if lic else None
    if data:
        info.update(estado="activa", serial=data["serial"], nivel=str(data.get("nivel") or "normal"),
                    canales=max(DEFAULT_CHANNELS, int(data.get("canales") or DEFAULT_CHANNELS)))
        return info
    grace = _read_json(grace_file)
    if isinstance(grace, dict) and set(grace.get("hw") or []) & set(hw):
        try:
            until = dt.date.fromisoformat(str(grace.get("hasta")))
        except ValueError:
            until = None
        if until and today <= until:
            info.update(estado="gracia", hasta=until.isoformat())
    return info


def start_grace(today=None, grace_file=GRACE_FILE, hw=None):
    """Installer, on a box that was already in use: keep playing while it activates."""
    if grace_file.exists():
        return
    today = today or dt.date.today()
    grace_file.parent.mkdir(parents=True, exist_ok=True)
    grace_file.write_text(json.dumps({
        "hasta": (today + dt.timedelta(days=GRACE_DAYS)).isoformat(),
        "hw": hardware_ids() if hw is None else hw,
    }))


def main(argv):
    if "--check" in argv:
        if os.environ.get("TREXBITES_LICENCIA") == "none":
            return 0
        return 0 if status()["estado"] in ("activa", "gracia") else 1
    if "--gracia" in argv:
        start_grace()
        return 0
    print(json.dumps({k: v for k, v in status().items() if k != "hw"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

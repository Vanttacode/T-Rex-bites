"""End-to-end test with the real FieldStation42 (run by GitHub on every version).

Builds a TV like an installed one: the library, a scheduled channel and an
all-day channel (with names that have spaces), short test videos, the
schedule; then runs the real player on a virtual screen and checks that:
  - every channel plays a video (not black, not "no schedule")
  - changing channels from the API (what the phone remote does) works
  - refreshing channels (trexbites-refresh.py) keeps the program on the air
    and the next video plays from the rebuilt schedule
  - an older (v0.5) layout is moved into the library and still plays

    python3 ci/engine-test.py <FieldStation42 folder>      (needs mpv, ffmpeg, xvfb-run)
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "panel"))

from trexbites_panel import channels, library, migrate  # noqa: E402

FS42 = Path(sys.argv[1]).resolve()
PY = str(FS42 / "env" / "bin" / "python3")
API = "http://127.0.0.1:4242"
KEY = "ci-test-key-1234567890"


def step(msg):
    print(f"\n=== {msg}", flush=True)


def video(path, seconds, color):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:size=320x240:rate=10",
                    "-f", "lavfi", "-i", "sine", "-t", str(seconds), "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", "-shortest", str(path)], check=True)


def api(path, method="GET"):
    req = urllib.request.Request(API + path, method=method, headers={"x-api-key": KEY})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"{}")


def status():
    return api("/player/status")


def wait_for(check, what, timeout=90):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = status()
            if check(last):
                return last
        except OSError:
            pass
        time.sleep(2)
    raise SystemExit(f"FALLÓ: {what}. Último estado: {last}")


def fs42(*args):
    result = subprocess.run([PY, "station_42.py", *args], cwd=FS42, capture_output=True, text=True)
    if result.returncode != 0 or "error" in result.stdout.lower().replace("no errors", ""):
        print(result.stdout[-3000:], result.stderr[-3000:])
    return result


def setup_new_layout():
    step("Biblioteca y canales como una tele instalada")
    confs = FS42 / "confs"
    confs.mkdir(exist_ok=True)
    (confs / "main_config.json").write_text(json.dumps({"api_key": KEY, "server_port": 4242}))
    lib = library.root(FS42)
    for i in range(3):
        video(lib / "dibujos" / f"0{i + 1} - Dibujo.mp4", 25, ["red", "green", "blue"][i])
        video(lib / "videos_musicales" / "oliver_tree" / f"Cancion {i + 1}.mp4", 20, ["yellow", "purple", "orange"][i])
    library.save(FS42, [{"tag": "dibujos", "label": "Dibujos animados", "programs": []},
                        {"tag": "videos_musicales", "label": "Videos musicales",
                         "programs": [{"tag": "oliver_tree", "label": "Oliver Tree"}]}])
    tags = [t for t, _ in library.content_tags(library.load(FS42))]
    stations = []
    sched = channels.new_station_conf(stations, "T-Rex TV", 3, "schedule", ["dibujos"], tags, fs42_dir=FS42)
    # on the air all day, so the test works at any hour
    sched = channels.set_blocks(sched, {d: [{"start": 0, "end": 24, "kind": "show", "tags": ["dibujos"], "mode": "order"}]
                                        for d in channels.DAYS}, tags)
    stations.append(sched)
    allday = channels.new_station_conf(stations, "Oliver TV", 5, "allday", ["videos_musicales/oliver_tree"], tags,
                                       fs42_dir=FS42)
    for conf in (sched, allday):
        own = library.root(FS42) / channels.channel_dir(conf)
        video(own / channels.BUMP_DIR / "_ident_trexbites.mp4", 3, "black")
        (confs / f"{library.slugify(conf['network_name'])}.json").write_text(json.dumps({"station_conf": conf}))
    # like the installer: the generic "A continuación" until each program's own is made
    generic = FS42 / "runtime" / "_a_continuacion_trexbites.mp4"
    video(generic, 5, "navy")
    assert channels.fill_next_up([sched], FS42, generic) == 1


def setup_old_layout():
    step("Un canal como los de la versión 0.5 (carpetas propias), para la mudanza")
    old = {"network_name": "DinoLoop", "network_long_name": "Dino Loop", "channel_number": 7,
           "network_type": "loop", "content_dir": "catalog/dino_loop"}
    (FS42 / "confs" / "dino_loop.json").write_text(json.dumps({"station_conf": old}))
    for i in range(2):
        video(FS42 / "catalog" / "dino_loop" / f"dino{i}.mp4", 20, "teal")
    moved = migrate.migrate(FS42 / "confs", FS42)
    renamed = migrate.sync_names(FS42 / "confs")
    assert moved == 1 and renamed == 1, (moved, renamed)
    assert (library.root(FS42) / "dino_loop" / "dino0.mp4").exists()


def main():
    for path in ("runtime", "catalog"):
        (FS42 / path).mkdir(exist_ok=True)
    for f in ("static.mp4", "signoff.mp4", "off_air_pattern.mp4", "standby.png", "brb.png"):
        if not (FS42 / "runtime" / f).exists():
            shutil.copy(FS42 / "docs" / f, FS42 / "runtime" / f)
    setup_new_layout()
    setup_old_layout()

    step("Programación con el motor real")
    for args in (("--rebuild_catalog",), ("--add_week",)):
        out = fs42(*args)
        assert out.returncode == 0, f"station_42 {args} falló"
    assert "Error adding" not in out.stdout, out.stdout[-2000:]

    step("El reproductor en una pantalla virtual")
    player = subprocess.Popen(["xvfb-run", "-a", "-s", "-screen 0 1280x720x24", PY, "field_player.py", "--transition", "long"],
                              cwd=FS42, stdout=open("/tmp/player.log", "w"), stderr=subprocess.STDOUT,
                              start_new_session=True)
    try:
        wait_for(lambda s: s.get("status") == "playing", "el reproductor no arrancó", 120)
        for number in (3, 5, 7):
            api(f"/player/channels/{number}")
            # a program, a commercial or the channel's clip: anything but off-air / nothing
            s = wait_for(lambda s, n=number: s.get("channel_number") == n and s.get("status") == "playing"
                         and s.get("content_type") not in ("off_air", "sign_off", None)
                         and (FS42 / (s.get("file_path") or "-")).exists(),
                         f"el canal {number} no pasa videos")
            print(f"canal {number}: {s.get('network_name')} → {s.get('file_path')}")
        api("/player/channels/5")
        wait_for(lambda s: s.get("channel_number") == 5 and "oliver_tree" in (s.get("file_path") or ""),
                 "Oliver TV no pasa Oliver Tree")

        step("Actualizar canales sin cortar lo que se ve")
        before = status()
        result = subprocess.run([PY, str(REPO / "system" / "trexbites-refresh.py"), "T-Rex TV", "Oliver TV"],
                                cwd=FS42, capture_output=True, text=True)
        print(result.stdout, result.stderr[-2000:])
        assert result.returncode == 0 and result.stdout.count('"ok": true') == 2
        time.sleep(3)
        after = status()
        assert after.get("file_path") == before.get("file_path"), "la actualización cortó el video en el aire"
        wait_for(lambda s: s.get("file_path") != before.get("file_path") and s.get("status") == "playing",
                 "después de actualizar no siguió el próximo video", 60)
        print("✅ todo bien")
    finally:
        # the player, its API server and the virtual screen all go
        import signal
        try:
            os.killpg(player.pid, signal.SIGTERM)
            player.wait(10)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(player.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log = Path("/tmp/player.log").read_text(errors="replace")
        errors = [line for line in log.splitlines() if "Traceback" in line or "ERROR" in line]
        if errors:
            print("\n".join(errors[-30:]))


if __name__ == "__main__":
    main()

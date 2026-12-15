#!/usr/bin/env bash
# T-Rex Bites updater, installed as /opt/trexbites/bin/trexbites-update.
#
#   trexbites-update check   say whether a newer version exists (no changes)
#   trexbites-update apply   download it from GitHub Releases and install it
#
# The panel starts "apply" through trexbites-update.service (as root). Videos,
# channels, schedules, PIN, WiFi and history are never touched: the installer
# only replaces program files. If the install fails, the previous panel and
# installer come back.
set -euo pipefail

PREFIX=/opt/trexbites
INSTALLER_DIR=/opt/trexbites-installer
STATE_DIR=/var/lib/trexbites
STATE=$STATE_DIR/update.json
LOG=/var/log/trexbites-update.log
# shellcheck source=../upstream/trexbites.conf
source "$PREFIX/trexbites.conf"

CURRENT=$(tr -d '[:space:]' < "$PREFIX/VERSION" 2>/dev/null || echo "0.0.0")

state() {  # state <status> <message> [version]
    python3 - "$STATE" "$1" "$2" "${3:-}" "$CURRENT" <<'PY'
import json, sys, time
path, status, message, version, current = sys.argv[1:6]
json.dump({"status": status, "message": message, "version": version,
           "current": current, "time": int(time.time())}, open(path, "w"))
PY
}

# newest published release: "<tag> <bundle url> <sha256 url>"
latest_release() {
    curl -fsSL --retry 3 "https://api.github.com/repos/$TREX_REPO/releases?per_page=10" | python3 -c '
import json, sys
for rel in json.load(sys.stdin):
    if rel.get("draft"):
        continue
    tag = rel["tag_name"]
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    bundle = f"trexbites-update-{tag}.tar.gz"
    if bundle in assets and bundle + ".sha256" in assets:
        print(tag, assets[bundle], assets[bundle + ".sha256"])
        break
'
}

is_newer() {  # is_newer <candidate> <current>: version order, "1.0" > "1.0-beta"
    python3 - "$1" "$2" <<'PY'
import re, sys
def key(v):
    v = v.lstrip("v")
    main, _, pre = v.partition("-")
    nums = [int(x) for x in re.findall(r"\d+", main)][:3] + [0, 0, 0]
    return nums[:3] + [0 if pre else 1, pre]
sys.exit(0 if key(sys.argv[1]) > key(sys.argv[2]) else 1)
PY
}

cmd=${1:-check}
mkdir -p "$STATE_DIR"

release=$(latest_release || true)
if [ -z "$release" ]; then
    state error "No se pudo consultar GitHub. ¿La tele tiene internet?"
    exit 1
fi
read -r TAG BUNDLE_URL SUM_URL <<< "$release"

if ! is_newer "$TAG" "$CURRENT"; then
    state current "Ya tienes la última versión ($CURRENT)." "$TAG"
    echo "Ya está al día ($CURRENT)."
    exit 0
fi

if [ "$cmd" = check ]; then
    state available "Hay una versión nueva: $TAG" "$TAG"
    echo "Disponible: $TAG"
    exit 0
fi
[ "$cmd" = apply ] || { echo "uso: trexbites-update check|apply" >&2; exit 2; }

exec >> "$LOG" 2>&1
echo "=== Actualización a $TAG ($(date)) ==="
state running "Descargando $TAG…" "$TAG"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
curl -fsSL --retry 4 "$BUNDLE_URL" -o "$WORK/bundle.tar.gz"
curl -fsSL --retry 4 "$SUM_URL" -o "$WORK/bundle.sha256"
EXPECTED=$(awk '{print $1}' "$WORK/bundle.sha256")
ACTUAL=$(sha256sum "$WORK/bundle.tar.gz" | awk '{print $1}')
if [ "$EXPECTED" != "$ACTUAL" ]; then
    state error "La descarga llegó dañada. Inténtalo de nuevo." "$TAG"
    exit 1
fi
mkdir "$WORK/new"
tar -xzf "$WORK/bundle.tar.gz" -C "$WORK/new"
[ -x "$WORK/new/system/install-trexbites.sh" ] || { state error "Paquete de actualización inválido." "$TAG"; exit 1; }

state running "Instalando $TAG (la tele puede reiniciarse un momento)…" "$TAG"
FS42_DIR=$PREFIX/fieldstation42
LIBRARY_INDEX=/srv/trexbites/catalog/biblioteca/.trexbites.json
# what goes back if the new version doesn't work: program files and settings
# (videos are never touched by an update)
BACKUP=$STATE_DIR/antes-de-actualizar
rm -rf "$BACKUP"
mkdir -p "$BACKUP"
cp -a "$PREFIX/panel" "$BACKUP/panel"
[ -d "$PREFIX/bin" ] && cp -a "$PREFIX/bin" "$BACKUP/bin"
cp -a "$PREFIX/VERSION" "$BACKUP/VERSION" 2>/dev/null || true
[ -d "$INSTALLER_DIR" ] && cp -a "$INSTALLER_DIR" "$BACKUP/installer"
[ -d "$FS42_DIR/confs" ] && cp -a "$FS42_DIR/confs" "$BACKUP/confs"
[ -f "$LIBRARY_INDEX" ] && cp -a "$LIBRARY_INDEX" "$BACKUP/biblioteca.json"
cp -a /home/tv/.config/systemd/user "$BACKUP/user-units" 2>/dev/null || true

restore() {
    echo "!!! $1: vuelvo a la versión anterior"
    rm -rf "$PREFIX/panel" "$INSTALLER_DIR"
    cp -a "$BACKUP/panel" "$PREFIX/panel"
    [ -d "$BACKUP/bin" ] && rm -rf "${PREFIX:?}/bin" && cp -a "$BACKUP/bin" "$PREFIX/bin"
    [ -f "$BACKUP/VERSION" ] && cp -a "$BACKUP/VERSION" "$PREFIX/VERSION"
    [ -d "$BACKUP/installer" ] && cp -a "$BACKUP/installer" "$INSTALLER_DIR"
    if [ -d "$BACKUP/confs" ]; then
        rm -rf "$FS42_DIR/confs" && cp -a "$BACKUP/confs" "$FS42_DIR/confs"
    fi
    [ -f "$BACKUP/biblioteca.json" ] && cp -a "$BACKUP/biblioteca.json" "$LIBRARY_INDEX"
    if [ -d "$BACKUP/user-units" ]; then
        rm -rf /home/tv/.config/systemd/user && cp -a "$BACKUP/user-units" /home/tv/.config/systemd/user
    fi
    systemctl restart trexbites-panel.service || true
    systemctl --user --machine=tv@ daemon-reload 2>/dev/null || true
    systemctl --user --machine=tv@ restart fs42.service 2>/dev/null || true
    CURRENT=$(tr -d '[:space:]' < "$PREFIX/VERSION" 2>/dev/null || echo "$CURRENT")
    state error "$1. Se volvió a la versión anterior. Detalle en $LOG" "$TAG"
    exit 1
}

# the new version must answer: the panel, and the TV player if it was running
healthy() {
    local player_was_on=$1 _
    for _ in $(seq 1 40); do
        sleep 3
        curl -fsS -m 3 -o /dev/null http://127.0.0.1/api/session || continue
        if [ "$player_was_on" = 1 ]; then
            systemctl --user --machine=tv@ is-active --quiet fs42.service 2>/dev/null || continue
        fi
        return 0
    done
    return 1
}

player_was_on=0
systemctl --user --machine=tv@ is-active --quiet fs42.service 2>/dev/null && player_was_on=1

rm -rf "$INSTALLER_DIR"
cp -a "$WORK/new" "$INSTALLER_DIR"
if ! "$INSTALLER_DIR/system/install-trexbites.sh"; then
    restore "Falló la instalación"
fi
state running "Revisando que la tele funcione con $TAG…" "$TAG"
if ! healthy "$player_was_on"; then
    restore "La versión nueva no arrancó bien"
fi
CURRENT=$(tr -d '[:space:]' < "$PREFIX/VERSION")
state "done" "Actualizada a $TAG." "$TAG"
echo "=== Listo: $TAG ==="

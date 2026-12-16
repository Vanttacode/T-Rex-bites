#!/usr/bin/env bash
# T-Rex Bites: install on a computer that already has Linux, with one command.
#
#   curl -fsSL https://trexbites.vercel.app/instalar.sh | sudo bash
#
# For machines the USB installer can't boot: Raspberry Pi 4 / 5 (Raspberry Pi
# OS Lite 64-bit), other ARM boards (Armbian), or a PC that already runs
# Debian 13 or Ubuntu 24.04 or newer. Needs internet while installing.
#
# Options (environment variables, before "bash"):
#   TREX_VERSION=v1.3.0     a specific version (default: the newest one)
#   TREX_RAMA=nombre        test version from a branch of the repository
set -euo pipefail

REPO="Vanttacode/T-Rex-bites"
DEST=/opt/trexbites-installer

say() { printf '\n\033[1;33m>>> %s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fail "Ejecútalo como administrador:  curl -fsSL https://trexbites.vercel.app/instalar.sh | sudo bash"

say "Revisando el equipo"
ARCH=$(dpkg --print-architecture 2>/dev/null || true)
case "$ARCH" in
    amd64|arm64) ;;
    armhf|armel|i386) fail "Este sistema es de 32 bits ($ARCH). T-Rex Bites necesita uno de 64 bits (en Raspberry Pi: Raspberry Pi OS Lite 64-bit)." ;;
    *) fail "Este sistema no usa paquetes de Debian (no encontré dpkg). Usa Debian 13, Raspberry Pi OS, Armbian o Ubuntu 24.04+." ;;
esac
# shellcheck source=/dev/null
. /etc/os-release
GLIBC=$(ldd --version 2>/dev/null | head -n1 | grep -oE '[0-9]+\.[0-9]+$' || echo 0)
# Debian 13 (trixie) has glibc 2.41, Ubuntu 24.04 2.39: the TV engine needs 2.39+
if [ "$(printf '%s\n2.39\n' "$GLIBC" | sort -V | head -n1)" != "2.39" ]; then
    fail "Este sistema ($PRETTY_NAME) es muy antiguo. Necesita Debian 13, Raspberry Pi OS basado en Debian 13, Armbian (trixie) o Ubuntu 24.04+."
fi
RAM_MB=$(awk '/^MemTotal:/ { print int($2 / 1024) }' /proc/meminfo)
echo "Sistema: $PRETTY_NAME · $ARCH · ${RAM_MB} MB de RAM"
[ "$RAM_MB" -ge 900 ] || echo "(aviso) Menos de 1 GB de RAM: puede funcionar lento."

say "Preparando herramientas"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q || true
apt-get install -y -q --no-install-recommends curl ca-certificates tar >/dev/null

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
if [ -n "${TREX_RAMA:-}" ]; then
    say "Descargando T-Rex Bites (rama de prueba $TREX_RAMA)"
    curl -fsSL --retry 4 "https://github.com/$REPO/archive/refs/heads/$TREX_RAMA.tar.gz" -o "$TMP/src.tar.gz"
    mkdir "$TMP/src"
    tar -xzf "$TMP/src.tar.gz" -C "$TMP/src" --strip-components=1
    mkdir -p "$TMP/new/panel"
    cp -r "$TMP/src/system" "$TMP/src/upstream" "$TMP/src/VERSION" "$TMP/new/"
    cp -r "$TMP/src/panel/trexbites_panel" "$TMP/src/panel/static" "$TMP/src/panel/requirements.txt" "$TMP/new/panel/"
else
    say "Buscando la última versión de T-Rex Bites"
    curl -fsSL --retry 4 "https://api.github.com/repos/$REPO/releases?per_page=20" -o "$TMP/releases.json"
    if [ -n "${TREX_VERSION:-}" ]; then
        URL=$(grep -oE "https://[^\"]*/releases/download/$TREX_VERSION/trexbites-update-[^\"]*\.tar\.gz\"" "$TMP/releases.json" | head -n1 | tr -d '"')
    else
        URL=$(grep -oE 'https://[^"]*/releases/download/[^"]*/trexbites-update-[^"]*\.tar\.gz"' "$TMP/releases.json" | head -n1 | tr -d '"')
    fi
    [ -n "$URL" ] || fail "No encontré una versión para instalar en GitHub."
    echo "$URL"
    curl -fsSL --retry 4 "$URL" -o "$TMP/bundle.tar.gz"
    if curl -fsSL --retry 4 "$URL.sha256" -o "$TMP/bundle.sha256" 2>/dev/null; then
        (cd "$TMP" && [ "$(cut -d' ' -f1 bundle.sha256)" = "$(sha256sum bundle.tar.gz | cut -d' ' -f1)" ]) \
            || fail "La descarga llegó dañada. Vuelve a intentarlo."
    fi
    mkdir "$TMP/new"
    tar -xzf "$TMP/bundle.tar.gz" -C "$TMP/new"
fi
[ -x "$TMP/new/system/install-trexbites.sh" ] || chmod +x "$TMP/new/system/install-trexbites.sh"

rm -rf "$DEST"
mkdir -p "$DEST"
cp -a "$TMP/new/." "$DEST/"

say "Instalando T-Rex Bites (10 a 30 minutos según el equipo y la conexión)"
"$DEST/system/install-trexbites.sh"

say "¡Listo! Reinicia el equipo:  sudo reboot"
echo "Después de reiniciar, la tele muestra un código para activarla con T-Rex Bites."

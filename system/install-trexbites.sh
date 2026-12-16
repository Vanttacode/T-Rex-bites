#!/usr/bin/env bash
# T-Rex Bites installer: turns a minimal Debian 13 (trixie) into a TV channel box.
#
# It runs automatically from the T-Rex Bites USB installer, and can also be run
# by hand on an existing minimal Debian:   sudo ./system/install-trexbites.sh
#
# It is safe to run again: it never overwrites channels, videos or the PIN.
#
# Two modes:
#   offline  the USB built by iso/build-iso.sh carries every package, Python
#            library and FieldStation42 itself in ../offline: no internet needed
#   online   anything else (for example a git clone): downloads what it needs
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../upstream/fieldstation42.conf
source "$SRC_DIR/upstream/fieldstation42.conf"

TV_USER=tv
TV_HOME=/home/$TV_USER
PREFIX=/opt/trexbites
FS42_DIR=$PREFIX/fieldstation42
PANEL_DIR=$PREFIX/panel
MEDIA_DIR=/srv/trexbites
STATE_DIR=/var/lib/trexbites
LOG=/var/log/trexbites-install.log
HOSTNAME_TV=trexbites
OFFLINE_DIR=$SRC_DIR/offline
OFFLINE_LIST=/etc/apt/sources.list.d/trexbites-offline.list

if [ "$(id -u)" -ne 0 ]; then
    echo "Este instalador necesita ejecutarse como administrador (sudo)." >&2
    exit 1
fi

exec > >(tee -a "$LOG") 2>&1
echo "=== T-Rex Bites: instalación iniciada $(date) ==="

# ---------------------------------------------------------------------------
# What this machine has. T-Rex Bites runs on any 64-bit computer (PC, mini PC,
# laptop, Raspberry Pi 4/5 and other ARM boards) with Debian 13 or a system
# based on it. Little memory or disk only gets a warning.
ARCH=$(dpkg --print-architecture 2>/dev/null || uname -m)
case "$ARCH" in
    amd64|arm64) ;;
    *)
        echo "ERROR: T-Rex Bites necesita un equipo de 64 bits (amd64 o arm64); este es $ARCH." >&2
        echo "En una Raspberry Pi, instala la versión de 64 bits de Raspberry Pi OS." >&2
        exit 1
        ;;
esac
RAM_MB=$(awk '/^MemTotal:/ { print int($2 / 1024) }' /proc/meminfo)
DISK_GB=$(df -P -BG / | awk 'NR == 2 { gsub("G", "", $4); print $4 }')
echo "Equipo: $ARCH, ${RAM_MB} MB de RAM, ${DISK_GB} GB libres en el disco."
if [ "${RAM_MB:-0}" -lt 1500 ]; then
    echo "(aviso) Poca memoria: la tele funciona, pero el panel puede andar lento. Se usará memoria comprimida (zram)."
fi
if [ "$ARCH" = amd64 ] && ! grep -qw sse4_1 /proc/cpuinfo; then
    echo "(aviso) Procesador muy antiguo (sin SSE4.1): la tele puede cerrarse sola. Ver docs/HARDWARE.md."
fi
if [ "${DISK_GB:-0}" -lt 4 ] && [ ! -f "$STATE_DIR/installed" ]; then
    echo "ERROR: quedan solo ${DISK_GB} GB libres; T-Rex Bites necesita al menos 4 GB (más el espacio para videos)." >&2
    exit 1
fi

# systemd is not running inside the installer's chroot: only enable units there
if [ -d /run/systemd/system ] && ! systemd-detect-virt --chroot -q 2>/dev/null; then
    LIVE_SYSTEMD=1
else
    LIVE_SYSTEMD=0
fi

as_tv() { runuser -u "$TV_USER" -- "$@"; }
step() { echo; echo ">>> $*"; }
read_list() { grep -v -E '^\s*(#|$)' "$SRC_DIR/system/$1"; }

if [ -d "$OFFLINE_DIR/repo" ] && [ -d "$OFFLINE_DIR/wheels" ]; then
    OFFLINE=1
    echo "Modo sin internet: todo se instala desde el USB."
else
    OFFLINE=0
    echo "Modo con internet: se descarga lo necesario."
fi

# ---------------------------------------------------------------------------
export DEBIAN_FRONTEND=noninteractive
mapfile -t PACKAGES < <(read_list packages.txt)
mapfile -t OPTIONAL_PACKAGES < <(read_list packages-optional.txt)

if [ "$OFFLINE" = 1 ]; then
    step "Usando los paquetes incluidos en el USB"
    chmod -R a+rX "$OFFLINE_DIR"
    echo "deb [trusted=yes] file:$OFFLINE_DIR/repo ./" > "$OFFLINE_LIST"
    # only the USB's packages: the network may not exist yet
    APT=(apt-get -o "Dir::Etc::SourceList=$OFFLINE_LIST" -o "Dir::Etc::SourceParts=-")
    "${APT[@]}" update

    # where future updates come from, once the TV has internet
    if ! grep -qsE '^deb ' /etc/apt/sources.list && ! ls /etc/apt/sources.list.d/*.sources >/dev/null 2>&1; then
        cat > /etc/apt/sources.list <<'SOURCES'
deb http://deb.debian.org/debian trixie main non-free-firmware
deb http://deb.debian.org/debian trixie-updates main non-free-firmware
deb http://security.debian.org/debian-security trixie-security main non-free-firmware
SOURCES
    fi
else
    step "Activando repositorios de firmware (drivers de WiFi y video)"
    if [ -f /etc/apt/sources.list ]; then
        sed -i -E '/^deb(-src)? .*debian/ { / non-free-firmware/! s/$/ non-free-firmware/ }' /etc/apt/sources.list
    fi
    for f in /etc/apt/sources.list.d/*.sources; do
        [ -f "$f" ] || continue
        sed -i -E '/^Components:/ { / non-free-firmware/! s/$/ non-free-firmware/ }' "$f"
    done
    # a TV installed from the USB without internet still lists the USB ("cdrom")
    # as a package source: apt fails on it once the USB is gone
    for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list; do
        [ -f "$f" ] && sed -i -E 's|^(deb(-src)? +cdrom:)|# \1|' "$f"
    done
    if ! grep -qsE '^deb ' /etc/apt/sources.list /etc/apt/sources.list.d/*.list \
        && ! ls /etc/apt/sources.list.d/*.sources >/dev/null 2>&1; then
        cat > /etc/apt/sources.list <<'SOURCES'
deb http://deb.debian.org/debian trixie main non-free-firmware
deb http://deb.debian.org/debian trixie-updates main non-free-firmware
deb http://security.debian.org/debian-security trixie-security main non-free-firmware
SOURCES
    fi
    APT=(apt-get)
    # one broken source must not stop an update: what's already installed keeps working
    "${APT[@]}" update || echo "(aviso) apt-get update tuvo errores, sigo con lo que hay"
    mapfile -t -O "${#PACKAGES[@]}" PACKAGES < <(read_list packages-build.txt)
fi

step "Instalando paquetes del sistema"
if ! "${APT[@]}" install -y --no-install-recommends "${PACKAGES[@]}"; then
    # install them one by one, so one missing package doesn't block the rest
    echo "(aviso) instalación en bloque falló; pruebo paquete por paquete"
    "${APT[@]}" -f install -y || true
    missing=()
    for pkg in "${PACKAGES[@]}"; do
        "${APT[@]}" install -y --no-install-recommends "$pkg" || missing+=("$pkg")
    done
    if [ "${#missing[@]}" -gt 0 ]; then
        echo "(aviso) no se pudieron instalar: ${missing[*]}"
        # without these the TV can't work at all
        for pkg in python3 python3-venv mpv ffmpeg; do
            dpkg -s "$pkg" >/dev/null 2>&1 || { echo "ERROR: falta $pkg" >&2; exit 1; }
        done
    fi
fi

# hardware support: install whatever exists, skip the rest
for pkg in "${OPTIONAL_PACKAGES[@]}"; do
    "${APT[@]}" install -y --no-install-recommends "$pkg" || echo "(aviso) no se pudo instalar $pkg, sigo"
done

# small machines: compressed memory instead of a swap partition (also saves
# disk for videos). Up to half the RAM, compressed with zstd.
if [ -f /etc/default/zramswap ] || dpkg -s zram-tools >/dev/null 2>&1; then
    cat > /etc/default/zramswap <<'ZRAM'
# T-Rex Bites: compressed memory, so 1-2 GB machines run smoothly
ALGO=zstd
PERCENT=50
PRIORITY=100
ZRAM
    systemctl enable zramswap.service 2>/dev/null || true
fi

# ---------------------------------------------------------------------------
step "Creando el usuario de la tele ($TV_USER)"
if ! id "$TV_USER" >/dev/null 2>&1; then
    useradd -m -s /bin/bash "$TV_USER"
fi
for grp in audio video input render; do
    getent group "$grp" >/dev/null && usermod -aG "$grp" "$TV_USER"
done

# a box that was already in use (an update, or installing again)
WAS_INSTALLED=0
[ -f "$STATE_DIR/installed" ] && WAS_INSTALLED=1
mkdir -p "$PREFIX" "$MEDIA_DIR/catalog" "$MEDIA_DIR/.uploads" "$STATE_DIR"
chown "$TV_USER:$TV_USER" "$PREFIX" "$MEDIA_DIR" "$MEDIA_DIR/catalog" "$MEDIA_DIR/.uploads" "$STATE_DIR"

# ---------------------------------------------------------------------------
FS42_MARK="$FS42_DIR/.trexbites-commit"
as_tv mkdir -p "$FS42_DIR"
if [ "$(cat "$FS42_MARK" 2>/dev/null)" = "$FS42_COMMIT" ]; then
    step "FieldStation42 (motor de la tele) ya está en la versión $FS42_COMMIT"
elif [ "$OFFLINE" = 1 ]; then
    step "Copiando FieldStation42 (motor de la tele) desde el USB"
    # confs/ and runtime/ hold the person's settings: never overwritten
    as_tv tar -xzf "$OFFLINE_DIR/fieldstation42.tar.gz" -C "$FS42_DIR" --exclude=./confs --exclude=./runtime
    echo "$FS42_COMMIT" | as_tv tee "$FS42_MARK" >/dev/null
else
    step "Descargando FieldStation42 (motor de la tele) en la versión $FS42_COMMIT"
    FS42_TGZ=$(mktemp)
    curl -fsSL --retry 4 "${FS42_REPO%.git}/archive/$FS42_COMMIT.tar.gz" -o "$FS42_TGZ"
    as_tv tar -xzf "$FS42_TGZ" -C "$FS42_DIR" --strip-components=1 \
        --exclude='*/confs' --exclude='*/runtime'
    rm -f "$FS42_TGZ"
    echo "$FS42_COMMIT" | as_tv tee "$FS42_MARK" >/dev/null
fi

# videos live on /srv so the engine can be reinstalled without touching them
if [ ! -e "$FS42_DIR/catalog" ]; then
    as_tv ln -s "$MEDIA_DIR/catalog" "$FS42_DIR/catalog"
fi

step "Configurando canales"
as_tv mkdir -p "$FS42_DIR/confs"
has_channels=0
for conf in "$FS42_DIR"/confs/*.json; do
    if [ -f "$conf" ] && [ "$(basename "$conf")" != main_config.json ]; then
        has_channels=1
    fi
done
LIBRARY_DIR=$MEDIA_DIR/catalog/biblioteca
as_tv mkdir -p "$LIBRARY_DIR"
if [ "$has_channels" = 0 ]; then
    install -o "$TV_USER" -g "$TV_USER" -m 644 "$SRC_DIR"/system/defaults/confs/*.json "$FS42_DIR/confs/"
    if [ ! -f "$LIBRARY_DIR/.trexbites.json" ]; then
        install -o "$TV_USER" -g "$TV_USER" -m 644 "$SRC_DIR/system/defaults/biblioteca.json" "$LIBRARY_DIR/.trexbites.json"
    fi
fi
# channel helpers run straight from the source tree
trex_py() { (cd "$SRC_DIR/panel" && python3 -m "$@"); }
# channels made before the shared library (v0.5 and earlier) move into it;
# their videos are moved on the same disk, never copied or deleted
trex_py trexbites_panel.migrate --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR"
chown -R "$TV_USER:$TV_USER" "$FS42_DIR/confs" "$LIBRARY_DIR"
if [ ! -f "$FS42_DIR/confs/main_config.json" ]; then
    API_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
    cat > "$FS42_DIR/confs/main_config.json" <<EOF
{
  "server_host": "0.0.0.0",
  "server_port": 4242,
  "api_key": "$API_KEY",
  "schedule_agent": {"trigger_add_at": "day", "amount_to_add": "week"}
}
EOF
    chown "$TV_USER:$TV_USER" "$FS42_DIR/confs/main_config.json"
    chmod 600 "$FS42_DIR/confs/main_config.json"
fi

step "Instalando FieldStation42 (esto puede tardar varios minutos)"
# its installer asks to press Enter; with no keyboard input it just continues
if [ "$OFFLINE" = 1 ]; then
    # FieldStation42's own installer downloads its Python libraries one by one:
    # these pip settings make it take them from the USB instead
    as_tv env PIP_NO_INDEX=1 PIP_FIND_LINKS="$OFFLINE_DIR/wheels" \
        bash -c "cd '$FS42_DIR' && TERM=dumb bash install.sh </dev/null"
else
    as_tv bash -c "cd '$FS42_DIR' && TERM=dumb bash install.sh </dev/null"
fi
if [ ! -x "$FS42_DIR/env/bin/python3" ]; then
    echo "ERROR: FieldStation42 no quedó instalado (falta env/bin/python3)." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
step "Preparando las pantallas de T-Rex Bites"
MEDIA_ASSETS=$PREFIX/media
SCREENS=$SRC_DIR/system/media
mkdir -p "$MEDIA_ASSETS"
# raise BRAND when the screens in system/media change: updates then redo them all
BRAND=4
REBRAND=0
[ "$(cat "$MEDIA_ASSETS/.marca" 2>/dev/null)" = "$BRAND" ] || REBRAND=1

# a still screen with a soft tone, as a short video (same lengths as before,
# so the schedules already built keep fitting)
still_video() {  # screen.png seconds tone_hz volume out.mp4
    ffmpeg -hide_banner -loglevel error -y \
        -loop 1 -framerate 25 -i "$1" \
        -f lavfi -i "sine=frequency=$3:sample_rate=48000" \
        -t "$2" -vf "scale=1280:720,format=yuv420p" -af "volume=$4" \
        -c:v libx264 -preset veryfast -tune stillimage -c:a aac -shortest "$5.tmp.mp4" \
        && mv -f "$5.tmp.mp4" "$5"
}

for screen in a_dormir configurar_wifi se_acabo; do
    if [ "$REBRAND" = 1 ] || [ ! -f "$MEDIA_ASSETS/$screen.png" ]; then
        install -m 644 "$SCREENS/$screen.png" "$MEDIA_ASSETS/$screen.png"
    fi
done
PLACEHOLDER=$MEDIA_ASSETS/_bienvenida_trexbites.mp4
if [ "$REBRAND" = 1 ] || [ ! -f "$PLACEHOLDER" ]; then
    still_video "$SCREENS/bienvenida.png" 120 440 0.05 "$PLACEHOLDER"
fi
IDENT=$MEDIA_ASSETS/_ident_trexbites.mp4
if [ "$REBRAND" = 1 ] || [ ! -f "$IDENT" ]; then
    # short station ident that fills the gaps between programs
    still_video "$SCREENS/ident.png" 10 660 0.03 "$IDENT"
fi
# commercial breaks open with "Ya volvemos" and close with "A continuación"
YA_VOLVEMOS=$MEDIA_ASSETS/_ya_volvemos_trexbites.mp4
A_CONTINUACION=$MEDIA_ASSETS/_a_continuacion_trexbites.mp4
# T-Rex Bites' own music (original, no copyright) and ready-made commercials;
# the panel puts the music chosen in Comerciales under them
install -d -m 755 "$MEDIA_ASSETS/musica" "$MEDIA_ASSETS/comerciales"
install -m 644 "$SCREENS"/musica/*.flac "$MEDIA_ASSETS/musica/"
install -m 644 "$SCREENS"/comerciales/* "$MEDIA_ASSETS/comerciales/"
music_video() {  # screen.png seconds out.mp4: a still screen with the break music
    ffmpeg -hide_banner -loglevel error -y \
        -loop 1 -framerate 25 -i "$1" -stream_loop -1 -i "$MEDIA_ASSETS/musica/tanda.flac" \
        -t "$2" -vf "scale=1280:720,format=yuv420p" \
        -af "afade=in:d=0.2,afade=out:st=$(( $2 - 1 )):d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11" \
        -c:v libx264 -preset veryfast -tune stillimage -c:a aac -ar 48000 "$3.tmp.mp4" \
        && mv -f "$3.tmp.mp4" "$3"
}
if [ "$REBRAND" = 1 ] || [ ! -f "$YA_VOLVEMOS" ]; then
    music_video "$SCREENS/ya_volvemos.png" 5 "$YA_VOLVEMOS"
fi
if [ "$REBRAND" = 1 ] || [ ! -f "$A_CONTINUACION" ]; then
    music_video "$SCREENS/a_continuacion.png" 5 "$A_CONTINUACION"
fi
# what the panel needs to make each program's "A continuación" clip, and the guide's picture
for f in a_continuacion_marco.png a_continuacion.json guia.png; do
    install -m 644 "$SCREENS/$f" "$MEDIA_ASSETS/$f"
done
as_tv mkdir -p "$FS42_DIR/catalog/a_continuacion"
SIGNOFF=$MEDIA_ASSETS/fin_transmision.mp4
if [ "$REBRAND" = 1 ] || [ ! -f "$SIGNOFF" ]; then
    # T-Rex Bites' own "end of broadcast": logo, a goodnight and the test tone
    still_video "$SCREENS/fin_transmision.png" 30 1000 0.03 "$SIGNOFF"
fi
chmod 644 "$PLACEHOLDER" "$MEDIA_ASSETS/a_dormir.png" "$MEDIA_ASSETS/configurar_wifi.png" "$IDENT" \
    "$MEDIA_ASSETS/se_acabo.png" "$SIGNOFF" "$YA_VOLVEMOS" "$A_CONTINUACION"
trex_py trexbites_panel.migrate --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR" --signoff "$SIGNOFF"
# the break every channel shares: T-Rex Bites' commercials in it (unless turned off in Comerciales)
TANDA=$FS42_DIR/catalog/biblioteca/_tanda
if [ ! -d "$FS42_DIR/catalog/_tanda_apagados/trexbites" ]; then
    as_tv mkdir -p "$TANDA/trexbites"
    for video in "$MEDIA_ASSETS"/comerciales/*.mp4; do
        [ -f "$TANDA/trexbites/$(basename "$video")" ] || as_tv cp "$video" "$TANDA/trexbites/"
    done
fi
# T-REX BITES TV: the channel T-Rex Bites programs and updates every week. Until
# the first week arrives it plays T-Rex Bites' own clips.
STARTER=$FS42_DIR/catalog/biblioteca/_trexbitestv/inicio
as_tv mkdir -p "$STARTER"
for video in "$MEDIA_ASSETS"/comerciales/*.mp4 "$IDENT"; do
    [ -f "$video" ] && { [ -f "$STARTER/$(basename "$video")" ] || as_tv cp "$video" "$STARTER/"; }
done
trex_py trexbites_panel.migrate --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR" --trexbites-tv
chown -R "$TV_USER:$TV_USER" "$FS42_DIR/confs" "$FS42_DIR/catalog/a_continuacion"
# what the sleep screen shows: the panel points it at a_dormir.png or se_acabo.png
if [ ! -e "$STATE_DIR/pantalla.png" ]; then
    as_tv ln -sfn "$MEDIA_ASSETS/a_dormir.png" "$STATE_DIR/pantalla.png"
fi
# screens and sound settings, read by the TV helper (the panel rewrites it)
if [ ! -f "$STATE_DIR/tv.env" ]; then
    printf 'TREX_DISPLAY=auto\nTREX_VOLUME_START=50\nTREX_VOLUME_MAX=100\n' | as_tv tee "$STATE_DIR/tv.env" >/dev/null
fi

# FieldStation42 needs at least one video per category: empty folders get the sample clip
while IFS= read -r folder; do
    [ -n "$folder" ] || continue
    as_tv mkdir -p "$folder"
    # a category whose videos are all in program subfolders is not empty
    if [ -z "$(find "$folder" -type f ! -name '.*' -print -quit)" ]; then
        as_tv cp "$PLACEHOLDER" "$folder/_bienvenida_trexbites.mp4"
    elif [ "$REBRAND" = 1 ] && [ -f "$folder/_bienvenida_trexbites.mp4" ]; then
        as_tv cp "$PLACEHOLDER" "$folder/_bienvenida_trexbites.mp4"
    fi
done < <(trex_py trexbites_panel.channels --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR" --print-dirs)

# scheduled channels fill the gaps between programs with short clips
while IFS= read -r folder; do
    [ -n "$folder" ] || continue
    as_tv mkdir -p "$folder"
    depth=(-maxdepth 1)
    # the shared break counts T-Rex Bites' commercials in its subfolder
    [ "$(basename "$folder")" = _tanda ] && depth=()
    if [ -z "$(find "$folder" "${depth[@]}" -type f -print -quit)" ]; then
        as_tv cp "$IDENT" "$folder/_ident_trexbites.mp4"
    elif [ "$REBRAND" = 1 ] && [ -f "$folder/_ident_trexbites.mp4" ]; then
        as_tv cp "$IDENT" "$folder/_ident_trexbites.mp4"
    fi
    # the channel's cortinillas: pre/ opens each break, post/ closes it
    if [ "$(basename "$folder")" = bumps ]; then
        for pair in "pre:$YA_VOLVEMOS:_ya_volvemos_trexbites.mp4" "post:$A_CONTINUACION:_a_continuacion_trexbites.mp4"; do
            IFS=: read -r where src name <<< "$pair"
            as_tv mkdir -p "$folder/$where"
            if [ -z "$(find "$folder/$where" -maxdepth 1 -type f -print -quit)" ] \
                || { [ "$REBRAND" = 1 ] && [ -f "$folder/$where/$name" ]; }; then
                as_tv cp "$src" "$folder/$where/$name"
            fi
        done
    fi
done < <(trex_py trexbites_panel.channels --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR" --print-bump-dirs)
# the panel makes the break videos again with the music chosen in Comerciales
[ "$REBRAND" = 1 ] && rm -f "$STATE_DIR/tanda.firma"
echo "$BRAND" > "$MEDIA_ASSETS/.marca"

step "Preparando la programación inicial"
as_tv bash -c "cd '$FS42_DIR' && env/bin/python3 station_42.py --rebuild_catalog && env/bin/python3 station_42.py --add_week" \
    || echo "(aviso) la programación inicial no se pudo crear; la tele la creará al encenderse"

# ---------------------------------------------------------------------------
step "Instalando el panel web"
mkdir -p "$PANEL_DIR"
cp -r "$SRC_DIR/panel/trexbites_panel" "$SRC_DIR/panel/static" "$SRC_DIR/panel/requirements.txt" "$PANEL_DIR/"
chown -R "$TV_USER:$TV_USER" "$PANEL_DIR"
as_tv python3 -m venv "$PANEL_DIR/env"
if [ "$OFFLINE" = 1 ]; then
    as_tv "$PANEL_DIR/env/bin/pip" install --quiet --no-index --find-links "$OFFLINE_DIR/wheels" \
        -r "$PANEL_DIR/requirements.txt"
else
    as_tv "$PANEL_DIR/env/bin/pip" install --quiet --upgrade pip
    as_tv "$PANEL_DIR/env/bin/pip" install --quiet -r "$PANEL_DIR/requirements.txt"
fi

# ---------------------------------------------------------------------------
step "Instalando las actualizaciones a distancia"
install -m 644 "$SRC_DIR/VERSION" "$PREFIX/VERSION" 2>/dev/null || echo "0.0.0" > "$PREFIX/VERSION"
install -d "$PREFIX/bin"
install -m 755 "$SRC_DIR/system/trexbites-update.sh" "$PREFIX/bin/trexbites-update"
install -m 755 "$SRC_DIR/system/trexbites-alias.sh" "$PREFIX/bin/trexbites-alias"
install -m 755 "$SRC_DIR/system/trexbites-tvhelper.sh" "$PREFIX/bin/trexbites-tvhelper"
install -m 755 "$SRC_DIR/system/trexbites-audio.py" "$PREFIX/bin/trexbites-audio"
install -m 755 "$SRC_DIR/system/trexbites-refresh.py" "$PREFIX/bin/trexbites-refresh.py"
install -m 644 "$SRC_DIR/upstream/trexbites.conf" "$PREFIX/trexbites.conf"

# ---------------------------------------------------------------------------
step "Configurando el arranque directo a la tele"
cp -r "$SRC_DIR/system/rootfs/." /
install -d -o "$TV_USER" -g "$TV_USER" "$TV_HOME/.config/systemd/user"
cp -r "$SRC_DIR/system/home/tv/." "$TV_HOME/"
chmod +x "$TV_HOME/.xinitrc"
chown -R "$TV_USER:$TV_USER" "$TV_HOME"

# activation: the TV plays only with a license made for this box. Boxes sold
# before activation existed keep playing for a while and activate themselves.
if [ "$WAS_INSTALLED" = 1 ] && [ ! -f "$STATE_DIR/licencia.json" ]; then
    as_tv python3 "$PANEL_DIR/trexbites_panel/licencia.py" --gracia
fi

# channel logos and the channel banner are drawn by FieldStation42's OSD;
# osd/osd.json is the person's own file, so it is only written the first time
if [ ! -f "$FS42_DIR/osd/osd.json" ]; then
    install -o "$TV_USER" -g "$TV_USER" -m 644 "$SRC_DIR/system/defaults/osd.json" "$FS42_DIR/osd/osd.json"
fi
# the channel name keeps the person's color; only the old default becomes the logo's yellow
trex_py trexbites_panel.migrate --confs "$FS42_DIR/confs" --fs42 "$FS42_DIR" --osd "$FS42_DIR/osd/osd.json" || true
chown "$TV_USER:$TV_USER" "$FS42_DIR/osd/osd.json"
# transparent background, so only the logo shows over the video
install -m 644 "$SRC_DIR/panel/static/logo-trexbites.png" "$PREFIX/media/logo_trexbites.png"
install -d -o "$TV_USER" -g "$TV_USER" "$TV_HOME/.config/systemd/user/fs42.service.wants"
ln -sfn ../fs42-osd.service "$TV_HOME/.config/systemd/user/fs42.service.wants/fs42-osd.service"
chown -h "$TV_USER:$TV_USER" "$TV_HOME/.config/systemd/user/fs42.service.wants/fs42-osd.service"

# the TV starts when the tv user's screen session starts
install -d -o "$TV_USER" -g "$TV_USER" "$TV_HOME/.config/systemd/user/trexbites-x11.target.wants"
ln -sfn ../fs42.service "$TV_HOME/.config/systemd/user/trexbites-x11.target.wants/fs42.service"
chown -h "$TV_USER:$TV_USER" "$TV_HOME/.config/systemd/user/trexbites-x11.target.wants/fs42.service"
# picture and sound to the TV when it is plugged in by HDMI; volume limit
ln -sfn ../trexbites-tvhelper.service "$TV_HOME/.config/systemd/user/trexbites-x11.target.wants/trexbites-tvhelper.service"
chown -h "$TV_USER:$TV_USER" "$TV_HOME/.config/systemd/user/trexbites-x11.target.wants/trexbites-tvhelper.service"

# keep the tv user's services manager running even before the screen session
# starts, so the panel can always switch between the TV and "¡A dormir!"
mkdir -p /var/lib/systemd/linger
touch "/var/lib/systemd/linger/$TV_USER"

# never sleep: it's a TV
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target

step "Nombre en la red: $HOSTNAME_TV.local"
echo "$HOSTNAME_TV" > /etc/hostname
if grep -q '^127.0.1.1' /etc/hosts; then
    sed -i -E "s/^127\.0\.1\.1.*/127.0.1.1\t$HOSTNAME_TV/" /etc/hosts
else
    printf '127.0.1.1\t%s\n' "$HOSTNAME_TV" >> /etc/hosts
fi

step "Enlaces fijos al kernel"
if ! grep -qs '^do_symlinks *= *yes' /etc/kernel-img.conf; then
    sed -i '/^do_symlinks/d' /etc/kernel-img.conf 2>/dev/null || true
    echo "do_symlinks = yes" >> /etc/kernel-img.conf
fi
LATEST_KERNEL=$(find /boot -maxdepth 1 -name 'vmlinuz-*' | sort -V | tail -n 1)
if [ -n "$LATEST_KERNEL" ]; then
    KVER=${LATEST_KERNEL#/boot/vmlinuz-}
    ln -sfn "boot/vmlinuz-$KVER" /vmlinuz
    [ -e "/boot/initrd.img-$KVER" ] && ln -sfn "boot/initrd.img-$KVER" /initrd.img
fi

step "Menú de arranque"
if [ -f /etc/default/grub ]; then
    # keep "nomodeset" (installed in safe video mode: some graphics chips need it)
    SAFE_VIDEO=""
    grep -qE '^GRUB_CMDLINE_LINUX_DEFAULT=.*nomodeset' /etc/default/grub && SAFE_VIDEO=" nomodeset"
    sed -i -E "s/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT=\"quiet loglevel=3$SAFE_VIDEO\"/" /etc/default/grub
    # list other systems on the disk (a Linux or Windows installed before) in the menu
    if grep -q '^#\?GRUB_DISABLE_OS_PROBER' /etc/default/grub; then
        sed -i -E 's/^#?GRUB_DISABLE_OS_PROBER=.*/GRUB_DISABLE_OS_PROBER=false/' /etc/default/grub
    else
        echo 'GRUB_DISABLE_OS_PROBER=false' >> /etc/default/grub
    fi
    if command -v os-prober >/dev/null && [ -n "$(os-prober 2>/dev/null)" ]; then
        # shared computer: show the menu long enough to pick the other system
        echo "Encontré otro sistema en el disco: queda en el menú de arranque."
        sed -i -E 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=8/' /etc/default/grub
        sed -i -E 's/^#?GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub
    else
        # T-Rex Bites alone: straight to the TV
        sed -i -E 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/' /etc/default/grub
    fi
    update-grub || true
fi

systemctl enable avahi-daemon.service NetworkManager.service trexbites-panel.service trexbites-control-name.service
systemctl enable trexbites-firstboot.service
systemctl set-default multi-user.target

# home WiFi given when the USB was built (only for USBs made at home)
if [ -f "$SRC_DIR/wifi.conf" ]; then
    step "Guardando la red WiFi de la casa"
    # shellcheck source=/dev/null
    . "$SRC_DIR/wifi.conf"
    install -d -m 700 /etc/NetworkManager/system-connections
    NM_FILE=/etc/NetworkManager/system-connections/trexbites-casa.nmconnection
    (
        umask 077
        cat > "$NM_FILE" <<WIFI
[connection]
id=Casa
type=wifi
autoconnect=true

[wifi]
mode=infrastructure
ssid=$WIFI_SSID

[wifi-security]
key-mgmt=wpa-psk
psk=$WIFI_PASSWORD

[ipv4]
method=auto

[ipv6]
method=auto
WIFI
    )
    chmod 600 "$NM_FILE"
fi

touch "$STATE_DIR/installed"

if [ "$OFFLINE" = 1 ]; then
    # the USB copy is no longer needed: frees about 1 GB for videos
    rm -f "$OFFLINE_LIST"
    rm -rf "$OFFLINE_DIR"
fi
echo
echo "=== T-Rex Bites quedó instalado $(date) ==="
echo "Reinicia el equipo. Luego abre http://$HOSTNAME_TV.local en el computador y http://control.local en el teléfono (PIN 1234)."

if [ "$LIVE_SYSTEMD" = 1 ]; then
    systemctl daemon-reload
    systemctl restart avahi-daemon.service trexbites-panel.service || true
    systemctl restart trexbites-control-name.service || true
    # the tv user's own services (player, logo, bedtime screen)
    systemctl --user --machine="$TV_USER@" daemon-reload 2>/dev/null || true
    if systemctl --user --machine="$TV_USER@" is-active --quiet fs42.service 2>/dev/null; then
        systemctl --user --machine="$TV_USER@" restart fs42.service || true
    fi
    if systemctl --user --machine="$TV_USER@" is-active --quiet trexbites-x11.target 2>/dev/null; then
        systemctl --user --machine="$TV_USER@" restart trexbites-tvhelper.service || true
    fi
fi

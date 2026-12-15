#!/usr/bin/env bash
# T-Rex Bites TV helper, runs in the tv user's screen session
# (installed as /opt/trexbites/bin/trexbites-tvhelper, started by
# trexbites-tvhelper.service). Every few seconds it:
#   - sends the picture to the TV when one is plugged in by HDMI (or DisplayPort/VGA),
#     and back to the computer's own screen when it is unplugged
#   - sends the sound to the TV too
#   - keeps the volume at or below the maximum chosen in the panel
# Settings come from /var/lib/trexbites/tv.env (written by the panel):
#   TREX_DISPLAY=auto|tv|mirror|laptop  TREX_VOLUME_START=50  TREX_VOLUME_MAX=100
set -u
ENV_FILE=${TREX_ENV_FILE:-/var/lib/trexbites/tv.env}
STATE_FILE=${TREX_DISPLAY_STATE:-/var/lib/trexbites/display.json}
EVERY=4

TREX_DISPLAY=auto
TREX_VOLUME_START=50
TREX_VOLUME_MAX=100

read_settings() {
    TREX_DISPLAY=auto; TREX_VOLUME_START=50; TREX_VOLUME_MAX=100
    if [ -r "$ENV_FILE" ]; then
        # shellcheck source=/dev/null
        . "$ENV_FILE"
    fi
}

is_internal() {  # the computer's own panel
    case "$1" in eDP*|LVDS*|DSI*) return 0 ;; *) return 1 ;; esac
}

# "name name ..." of connected outputs
connected_outputs() {
    xrandr --query 2>/dev/null | awk '$2 == "connected" {print $1}'
}

apply_display() {  # apply_display <mode> <internal> <external>
    local mode=$1 int=$2 ext=$3
    if [ -z "$ext" ]; then
        [ -n "$int" ] && xrandr --output "$int" --auto --primary --pos 0x0
        return
    fi
    if [ -z "$int" ]; then
        xrandr --output "$ext" --auto --primary --pos 0x0
        return
    fi
    case "$mode" in
        laptop) xrandr --output "$int" --auto --primary --pos 0x0 --output "$ext" --off ;;
        mirror) xrandr --output "$ext" --auto --primary --pos 0x0 --output "$int" --auto --same-as "$ext" ;;
        *)      xrandr --output "$ext" --auto --primary --pos 0x0 --output "$int" --off ;;
    esac
}

# sound to the TV (HDMI) or to the computer: trexbites-audio switches the sound
# card's profile too (many start in "analog only", where HDMI doesn't exist)
AUDIO=${TREX_AUDIO:-/opt/trexbites/bin/trexbites-audio}
sound_ok=""

apply_sound() {  # apply_sound <tv|local>
    if "$AUDIO" "$1" >/dev/null 2>&1; then sound_ok=$1; else sound_ok=""; fi
}

volume_percent() {
    wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null | awk '{printf "%d", $2 * 100 + 0.5}'
}

restart_tv() {
    # the player and the on-screen logo size themselves to the screen when they start
    systemctl --user try-restart fs42.service fs42-osd.service
}

write_state() {
    printf '{"outputs": "%s", "internal": "%s", "external": "%s", "mode": "%s", "sound": "%s", "volume": "%s", "time": "%s"}\n' \
        "$1" "$2" "$3" "$4" "$5" "$(volume_percent)" "$(date -Iseconds)" > "$STATE_FILE.tmp" && mv "$STATE_FILE.tmp" "$STATE_FILE"
}

last=""
volume_set=0
while true; do
    read_settings
    outputs=$(connected_outputs | tr '\n' ' ')
    int=""; ext=""
    for out in $outputs; do
        if is_internal "$out"; then [ -z "$int" ] && int=$out; else [ -z "$ext" ] && ext=$out; fi
    done
    sig="$outputs|$TREX_DISPLAY"
    if [ -n "$ext" ] && [ "$TREX_DISPLAY" != laptop ]; then sound=tv; else sound=local; fi
    if [ -n "$outputs" ] && [ "$sig" != "$last" ]; then
        apply_display "$TREX_DISPLAY" "$int" "$ext"
        apply_sound "$sound"
        # first pass: the TV is just starting; later passes: a cable was plugged or unplugged
        [ -n "$last" ] && restart_tv
        last=$sig
        write_state "$outputs" "$int" "$ext" "$TREX_DISPLAY" "${sound_ok:-$sound (no se pudo)}"
    elif [ "$sound_ok" != "$sound" ]; then
        # a TV can take a few seconds to say it takes sound: keep trying
        apply_sound "$sound"
        [ "$sound_ok" = "$sound" ] && write_state "$outputs" "$int" "$ext" "$TREX_DISPLAY" "$sound"
    fi
    if [ "$volume_set" = 0 ] && [ -n "$(volume_percent)" ]; then
        wpctl set-volume @DEFAULT_AUDIO_SINK@ "${TREX_VOLUME_START}%" 2>/dev/null && volume_set=1
    fi
    vol=$(volume_percent)
    if [ -n "$vol" ] && [ "$vol" -gt "$TREX_VOLUME_MAX" ]; then
        wpctl set-volume @DEFAULT_AUDIO_SINK@ "${TREX_VOLUME_MAX}%" 2>/dev/null
    fi
    sleep "$EVERY"
done

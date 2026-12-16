#!/usr/bin/env bash
# Screen tests: the panel (computer and phone) and the phone remote, in a real
# browser, against a stand-in for FieldStation42. Fails on any JavaScript error.
#   ci/ui-test.sh        (needs: the panel's Python packages, node + playwright)
set -euo pipefail
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WORK=$(mktemp -d)
PIDS=()
cleanup() { [ "${#PIDS[@]}" -gt 0 ] && kill "${PIDS[@]}" 2>/dev/null; rm -rf "$WORK"; }
trap cleanup EXIT
mkdir -p "$WORK/catalog/biblioteca"
cp -r "$REPO/system/defaults/confs" "$WORK/"
cp "$REPO/system/defaults/biblioteca.json" "$WORK/catalog/biblioteca/.trexbites.json"
echo '{"api_key":"ui-test-key-123456789"}' > "$WORK/confs/main_config.json"
echo 'TREX_CANALES="4"' > "$WORK/trexbites.conf"
ffmpeg -loglevel error -y -f lavfi -i color=c=blue:size=320x240:rate=10 -t 3 -c:v libx264 "$WORK/sample.mp4"
FAKE_CONFS="$WORK/confs" python3 -m uvicorn --app-dir "$REPO/ci" fakefs42:app --port 4242 >"$WORK/fake.log" 2>&1 </dev/null &
PIDS+=($!)
TREXBITES_FS42_DIR="$WORK" TREXBITES_CONF="$WORK/trexbites.conf" TREXBITES_TV_FEED=none TREXBITES_LICENCIA=none TREXBITES_STATE="$WORK/panel.json" TREXBITES_HISTORY="$WORK/history.db" \
    TREXBITES_PLACEHOLDER="$WORK/sample.mp4" TREXBITES_IDENT="$WORK/sample.mp4" TREXBITES_POWER=none TREXBITES_WIFI=none \
    TREXBITES_UPDATE=none TREXBITES_USB=none TREXBITES_CONVERT=none TREXBITES_MEDIA_DIR="$WORK" \
    python3 -m uvicorn --app-dir "$REPO/panel" trexbites_panel.app:app --port 8088 >"$WORK/panel.log" 2>&1 </dev/null &
PIDS+=($!)
for _ in $(seq 1 30); do curl -fs -o /dev/null http://127.0.0.1:8088/api/session && break; sleep 1; done
if ! node "$REPO/ci/ui-test.js"; then
    tail -40 "$WORK/panel.log"
    exit 1
fi

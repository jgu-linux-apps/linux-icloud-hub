#!/usr/bin/env bash
# Runs the desktop widget extension in a headless, nested GNOME Shell that cannot touch the real session:
# its own D-Bus session bus and config/data/cache dirs, memory-capped (2 GB, no swap), only with >= 4 GB free.
# Usage: tests/widget-nested/run.sh OUTDIR SNAPSHOT_EN.json SNAPSHOT_PL.json
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
OUT=${1:?output dir}; EN=$(realpath "${2:?en snapshot}"); PL=$(realpath "${3:?pl snapshot}")
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$AVAIL_KB" -lt $((4 * 1024 * 1024)) ]; then
    echo "Only $((AVAIL_KB / 1024)) MB available, need 4096 MB. Not starting." >&2
    exit 2
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{config,data,cache,state,shots}
RUNTIME=$(mktemp -d "/run/user/$(id -u)/lih-test.XXXXXX")
chmod 700 "$RUNTIME"
EXT="$OUT/data/gnome-shell/extensions"
mkdir -p "$EXT"
cp -r "$SRC/widget-extension" "$EXT/linux-icloud-hub-widget@jgu"
glib-compile-schemas "$EXT/linux-icloud-hub-widget@jgu/schemas"
cp -r "$HERE/test-helper@jgu" "$EXT/wny-test-helper@jgu"
# stand-ins for the apps, so the clicks never start the real ones
mkdir -p "$OUT/data/applications"
for id in io.github.jaro.LinuxIcloudMail linux-icloud-calendar io.github.jaro.LinuxIcloudHub; do
    app=$id; [ "$id" = linux-icloud-calendar ] && app=org.jgu.test.Calendar      # an app id needs a dot
    cmd="python3 \"$HERE/fake-app.py\" $app \"$OUT/apps.log\""
    printf '[Desktop Entry]\nType=Application\nName=%s\nIcon=%s\nExec=%s\nActions=compose;\n\n[Desktop Action compose]\nName=New\nExec=%s mailto:\n' \
        "$id" "$id" "$cmd" "$cmd" > "$OUT/data/applications/$id.desktop"
done
: > "$OUT/apps.log"
trap 'for _ in 1 2 3 4 5; do rm -rf "$RUNTIME" 2>/dev/null && break; sleep 1; done' EXIT
systemd-run --user --scope --quiet -p MemoryMax=2G -p MemorySwapMax=0 \
    env -u WAYLAND_DISPLAY -u DISPLAY \
    HOME="$OUT" XDG_CONFIG_HOME="$OUT/config" XDG_DATA_HOME="$OUT/data" XDG_CACHE_HOME="$OUT/cache" \
    XDG_STATE_HOME="$OUT/state" XDG_RUNTIME_DIR="$RUNTIME" GSETTINGS_BACKEND=keyfile \
    dbus-run-session -- bash "$HERE/inner.sh" "$OUT" "$EN" "$PL"

#!/usr/bin/env bash
# Runs inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; EN=$2; PL=$3
case "$DBUS_SESSION_BUS_ADDRESS" in *"/run/user/$(id -u)/bus"*) echo "real session bus, refusing" >&2; exit 3;; esac
UUID=linux-icloud-hub-widget@jgu
SNAP="$XDG_CACHE_HOME/linux-icloud-hub/widget.json"
KEY=org.gnome.shell.extensions.linux-icloud-hub-widget
gs() { GSETTINGS_SCHEMA_DIR="$OUT/data/gnome-shell/extensions/$UUID/schemas" gsettings "$@"; }
put() { mkdir -p "$(dirname "$SNAP")"; python3 -c "import json,sys,time;d=json.load(open(sys.argv[1]));d['fetched']=int(time.time())-int(sys.argv[3]);d['mode']=sys.argv[4];json.dump(d,open(sys.argv[2]+'.tmp','w'))" "$1" "$SNAP" "${2:-30}" "${3:-auto}"; mv "$SNAP.tmp" "$SNAP"; }

gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['$UUID', 'wny-test-helper@jgu']"
gsettings set org.gnome.desktop.interface color-scheme default
gnome-shell --headless --wayland --no-x11 --virtual-monitor 1280x720 --wayland-display=lih-test-0 > "$OUT/shell.log" 2>&1 &
cleanup() { kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT
for _ in $(seq 60); do
    gdbus introspect --session -d org.jgu.WnyTest -o /org/jgu/WnyTest >/dev/null 2>&1 && break
    sleep 0.5
done
ev() { gdbus call --session -d org.jgu.WnyTest -o /org/jgu/WnyTest -m org.jgu.WnyTest.Eval "$1" | sed -e "s/^('//" -e "s/',)$//"; }
shot() { sleep 0.8; gdbus call --session -d org.jgu.WnyTest -o /org/jgu/WnyTest -m org.jgu.WnyTest.Screenshot "$OUT/shots/$1.png" >/dev/null; }
step() { echo; echo "== $*"; }
W="const w = Main.extensionManager.lookup('$UUID').stateObj;"
texts="const t = []; const walk = a => { if (a instanceof St.Label && a.text) t.push(a.text); a.get_children().forEach(walk); }; walk(w._actor);"

step "no snapshot yet"
ev "Main.overview.hide(); return Main.extensionManager.lookup('$UUID').state"
sleep 1
ev "$W $texts return {cls: w._actor.style_class, texts: t, inBg: w._actor.get_parent() === Main.layoutManager._backgroundGroup}"
shot 01-nodata

step "the hub writes a snapshot (EN) -> Mail + Calendar"
put "$EN"
sleep 2
ev "$W $texts return {cls: w._actor.style_class, x: w._actor.x, y: w._actor.y, w: w._actor.width, h: w._actor.height, texts: t}"
shot 02-medium-light

step "system dark -> dark frame"
gsettings set org.gnome.desktop.interface color-scheme prefer-dark
sleep 1
ev "$W return w._actor.style_class"
shot 03-medium-dark

step "hub forces light while the system is dark"
put "$EN" 30 light
sleep 2
ev "$W return w._actor.style_class"

step "small size"
put "$EN" 30 dark
gs set $KEY size small
sleep 1
ev "$W return {cls: w._actor.style_class, w: w._actor.width, h: w._actor.height}"
shot 04-small-dark
gs set $KEY size medium

step "Polish, 3 h old -> stale footer"
gsettings set org.gnome.desktop.interface color-scheme default
put "$PL" 10800
sleep 2
ev "$W $texts return t.slice(-3)"
shot 05-pl-stale-light

step "saved position kept inside the screen"
gs set $KEY position "(5000, 5000)"
sleep 1
ev "$W return [w._actor.x, w._actor.y, w._actor.width, w._actor.height]"
gs set $KEY position "(-1, -1)"

step "right click -> menu"
put "$EN"
sleep 2
ev "$W w._toggleMenu(); return {open: w._menu.isOpen, items: w._menu._getMenuItems().map(i => i.label?.text ?? '-')}"
shot 06-menu
ev "$W w._menu.close(); return true"

step "a damaged file -> no-data text, no crash"
echo '{broken' > "$SNAP.tmp" && mv "$SNAP.tmp" "$SNAP"
sleep 2
ev "$W $texts return t"

step "Hide widget -> extension disabled, card gone, enabled-extensions updated"
put "$EN"
sleep 1
ev "$W const it = (w._fillMenu(), w._menu._getMenuItems().find(i => i.label?.text === 'Hide widget')); it.activate(Clutter.get_current_event()); return true"
sleep 1
ev "return {state: Main.extensionManager.lookup('$UUID').state, frames: Main.layoutManager._backgroundGroup.get_children().filter(a => (a.style_class || '').includes('lih-frame')).length}"
gsettings get org.gnome.shell enabled-extensions

step "enable again over D-Bus (what the tray does)"
gdbus call --session -d org.gnome.Shell.Extensions -o /org/gnome/Shell/Extensions -m org.gnome.Shell.Extensions.EnableExtension "$UUID"
sleep 1
ev "return {state: Main.extensionManager.lookup('$UUID').state, frames: Main.layoutManager._backgroundGroup.get_children().filter(a => (a.style_class || '').includes('lih-frame')).length}"

step "shell errors"
grep -i -E "icloud hub widget|lih|JS ERROR|TypeError|already disposed|allocate a size" "$OUT/shell.log" | head -20
echo "== done"

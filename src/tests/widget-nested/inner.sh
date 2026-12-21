#!/usr/bin/env bash
# Runs inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; EN=$2; PL=$3
case "$DBUS_SESSION_BUS_ADDRESS" in *"/run/user/$(id -u)/bus"*) echo "real session bus, refusing" >&2; exit 3;; esac
UUID=linux-icloud-hub-widget@jgu
SNAP="$XDG_CACHE_HOME/linux-icloud-hub/widget.json"
KEY=org.gnome.shell.extensions.linux-icloud-hub-widget
gs() { GSETTINGS_SCHEMA_DIR="$OUT/data/gnome-shell/extensions/$UUID/schemas" gsettings "$@"; }
put() { mkdir -p "$(dirname "$SNAP")"; python3 -c "import json,sys,time;d=json.load(open(sys.argv[1]));d['fetched']=int(time.time())-int(sys.argv[3]);d['mode']=sys.argv[4]
n=int(time.time())
if d.get('cal',{}).get('state')=='ok':
    d['cal']['events'].insert(0,dict(title='Quick sync',start=n+60,end=n+120,allday=False,color='#0088FF'))
json.dump(d,open(sys.argv[2]+'.tmp','w'))" "$1" "$SNAP" "${2:-30}" "${3:-auto}"; mv "$SNAP.tmp" "$SNAP"; }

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
ev "$W w._menu._getMenuItems()[0].menu.open(false); return true"
shot 06-menu
MENU_BOTTOM=$(ev "$W const a = w._menu.actor; return a.get_transformed_position()[1] + a.height <= 720")
ev "$W w._menu.close(); return true"


# ---- clickable fields, with a real (virtual) pointer and finger ----
FAILED=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2', expected '$3'"; FAILED=1; fi; }
J="$W
const wait = ms => new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { r(); return GLib.SOURCE_REMOVE; }));
const seat = global.stage.context.get_backend().get_default_seat();
global.lihMouse ??= seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
const now = () => GLib.get_monotonic_time();
const all = a => [a, ...a.get_children().flatMap(all)];
const center = a => { const [x, y] = a.get_transformed_position(); return [x + a.width / 2, y + a.height / 2]; };
const field = text => { let a = all(w._actor).find(l => l instanceof St.Label && l.text.includes(text));
    while (a && !a.has_style_class_name?.('lih-field')) a = a.get_parent(); return a; };
const day = i => all(w._actor).filter(a => a.has_style_class_name?.('lih-day'))[i];
const move = async (x, y) => { global.lihMouse.notify_absolute_motion(now(), x, y); await wait(60); };
const button = async down => { global.lihMouse.notify_button(now(), Clutter.BUTTON_PRIMARY,
    down ? Clutter.ButtonState.PRESSED : Clutter.ButtonState.RELEASED); await wait(80); };
const click = async a => { await move(...center(a)); await button(true); await button(false); await wait(200); };
const texts = () => all(w._actor).filter(a => a instanceof St.Label).map(a => a.text);
"
js() { ev "$J $1"; }
opened() { sleep "${1:-1.5}"; tail -n 1 "$OUT/apps.log"; }
stop_apps() { pkill -f "$OUT/apps.log" || true; sleep 0.5; }

put "$EN"; gsettings set org.gnome.desktop.interface color-scheme default
gs set $KEY view both
sleep 2
check "the open menu fits on a 720 px screen" "$MENU_BOTTOM" true
step "click a day -> its events, same size; click it again -> upcoming"
check "size kept" "$(js "const h = w._actor.height, x = w._actor.x; await click(day(2)); return w._actor.height === h && w._actor.x === x;")" true
check "day selected" "$(js "return day(2).has_style_class_name('lih-selected')")" true
check "day's events" "$(js "return ['Project review', 'Spanish lesson', 'Dentist', 'Dinner with Lucas', 'Quick sync'].map(t => texts().includes(t))")" "[true,true,true,false,false]"
check "3 of 4" "$(js "return texts().includes('· 3 of 4')")" true
shot 07-day-light
js "await click(day(2)); await move(5, 700); return texts()"
check "again -> upcoming" "$(js "return [w._day, texts().includes('Quick sync')]")" "[null,true]"
js "await click(day(1)); return 1" >/dev/null
check "Upcoming link" "$(js "await click(field('Upcoming')); return w._day")" null
check "an empty day" "$(js "await click(day(3)); return texts().includes('No events on this day')")" true
check "selection survives a refresh" "$(js "w._refresh(); return w._day !== null")" true
check "nothing opened so far" "$(cat "$OUT/apps.log")" ""
js "w._selectDay(null); return 1" >/dev/null

step "mail fields"
js "await click(field('Emma Lee')); return 1" >/dev/null
check "message, Mail closed" "$(opened 4 | tr '\n' ' ')" "LinuxIcloudMail open-message INBOX 12 "
js "await click(field('Northwind Air')); return 1" >/dev/null
check "message, Mail running" "$(opened)" "LinuxIcloudMail open-message INBOX 13"
js "await click(all(w._actor).find(a => a.has_style_class_name?.('lih-pen'))); return 1" >/dev/null
check "pencil" "$(opened)" "LinuxIcloudMail start mailto:"
stop_apps
js "await click(field('unread in Inbox')); return 1" >/dev/null
check "unread count" "$(opened)" "LinuxIcloudMail start"
js "await click(field('Quick sync')); return 1" >/dev/null
check "event" "$(opened)" "Calendar start"
stop_apps

step "empty background does nothing; a drag that starts on a field only moves the widget"
LINES=$(wc -l < "$OUT/apps.log")
js "await move(w._actor.x + 4, w._actor.y + w._actor.height / 2); await button(true); await button(false); return 1" >/dev/null
check "dragged by -200,+100" "$(js "const [x0, y0] = [w._actor.x, w._actor.y], [x, y] = center(day(2)); await move(x, y); await button(true); await move(x - 90, y + 40); w._refresh(); await move(x - 200, y + 100); await button(false); await wait(200); return [w._actor.x - x0, w._actor.y - y0, w._day, w._grab, w._drag]")" "[-200,100,null,null,null]"
check "position saved" "$(js "const [x, y] = w._settings.get_value('position').deepUnpack(); return x === w._actor.x && y === w._actor.y")" true
check "nothing opened" "$(wc -l < "$OUT/apps.log")" "$LINES"
gs set $KEY position "(-1, -1)"
sleep 1

step "touch: a tap picks a day, a finger drag moves"
T="global.lihTouch ??= seat.create_virtual_device(Clutter.InputDeviceType.TOUCHSCREEN_DEVICE); const t = global.lihTouch;"
check "tap" "$(js "$T const [x, y] = center(day(2)); t.notify_touch_down(now(), 0, x, y); await wait(80); t.notify_touch_up(now(), 0); await wait(300); return day(2).has_style_class_name('lih-selected')")" true
check "finger drag" "$(js "$T const x0 = w._actor.x, [x, y] = center(day(4)); t.notify_touch_down(now(), 0, x, y); await wait(80); t.notify_touch_motion(now(), 0, x - 60, y); await wait(80); t.notify_touch_motion(now(), 0, x - 150, y); await wait(80); t.notify_touch_up(now(), 0); await wait(300); return [w._actor.x - x0, day(2).has_style_class_name('lih-selected'), w._drag]")" "[-150,true,null]"
gs set $KEY position "(-1, -1)"
js "w._selectDay(null); return 1" >/dev/null

step "views, both sizes, light EN and dark PL"
for size in medium small; do
    gs set $KEY size $size
    for view in both mail calendar today; do
        gs set $KEY view $view
        put "$EN" 30 light; sleep 1.2
        check "$size $view" "$(js "return [all(w._actor).filter(a => a.has_style_class_name?.('lih-card')).length, w._actor.style_class.includes('lih-view-$view')]")" "[$([ $view = both ] && echo 2 || echo 1),true]"
        shot "10-$size-$view-light-en"
        put "$PL" 30 dark; sleep 1.2
        [ $view = calendar ] && js "await click(day(2)); await move(5, 700); return texts()"
        shot "10-$size-$view-dark-pl"
        js "w._selectDay(null); return 1" >/dev/null
    done
done
put "$EN"; sleep 1
check "Today: mail line opens Mail" "$(js "await click(field('Unread: 3')); return 1" >/dev/null; opened)" "LinuxIcloudMail start"
stop_apps

step "the menu changes the view"
js "w._fillMenu(); w._menu._getMenuItems()[0].menu._getMenuItems().find(i => i.label?.text === 'Mail only').activate(Clutter.get_current_event()); return 1" >/dev/null
sleep 1
check "saved" "$(gs get $KEY view)" "'mail'"
check "shown" "$(js "return w._actor.style_class.includes('lih-view-mail')")" true

step "the choice survives turning the extension off and on"
gnome-extensions disable $UUID; sleep 1; gnome-extensions enable $UUID; sleep 1
check "view" "$(js "return w._actor.style_class.includes('lih-view-mail')")" true
gs set $KEY view both; gs set $KEY size medium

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
echo "== done, failed: $FAILED"
exit $FAILED

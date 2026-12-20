// SPDX-License-Identifier: GPL-3.0-or-later
// Linux iCloud Hub widget (linux-icloud-hub-widget@jgu): the hub's Mail + Calendar frame on the desktop,
// under the windows. It never goes online and never opens the mail database or the calendar: it only
// reads the snapshot the hub writes after each refresh (~/.cache/linux-icloud-hub/widget.json).
// Part of the JGu Linux Apps series. Created by: JGu. Supported by Claude.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import Pango from 'gi://Pango';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import * as View from './lib/view.js';

const APPS = {mail: 'io.github.jaro.LinuxIcloudMail.desktop', calendar: 'linux-icloud-calendar.desktop',
    hub: 'io.github.jaro.LinuxIcloudHub.desktop'};
const TICK_SECONDS = 60;
const DRAG_THRESHOLD = 4;
const VERTICAL = Clutter.Orientation.VERTICAL;

function snapshotPath() {
    return GLib.build_filenamev([GLib.get_user_cache_dir(), 'linux-icloud-hub', 'widget.json']);
}

function systemLang() {
    return GLib.get_language_names().some(l => l.startsWith('pl')) ? 'pl' : 'en';
}

function label(text, style, props = {}) {
    const l = new St.Label({text: text ?? '', style_class: style, y_align: Clutter.ActorAlign.CENTER, ...props});
    l.clutter_text.ellipsize = Pango.EllipsizeMode.END;
    return l;
}

export default class HubWidgetExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._iface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._snap = null;
        this._mtime = 0;

        this._actor = new St.Bin({style_class: 'lih-frame', reactive: true, track_hover: true});
        this._actor.connect('button-press-event', (a, e) => this._onPress(e));
        this._group = Main.layoutManager._backgroundGroup;
        this._group.add_child(this._actor);
        // a new wallpaper or monitor adds background actors on top: keep the widget above them
        this._childAdded = this._group.connect('child-added', () =>
            this._group.set_child_above_sibling(this._actor, null));

        this._signals = [
            [this._settings, this._settings.connect('changed', () => this._render())],
            [this._iface, this._iface.connect('changed::color-scheme', () => this._render())],
            [this._iface, this._iface.connect('changed::gtk-theme', () => this._render())],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', () => this._render())],
        ];
        this._buildMenu();
        this._sleepId = Gio.DBus.system.signal_subscribe('org.freedesktop.login1', 'org.freedesktop.login1.Manager',
            'PrepareForSleep', '/org/freedesktop/login1', null, Gio.DBusSignalFlags.NONE,
            (conn, sender, path, iface, signal, params) => {
                if (!params.deepUnpack()[0])
                    this._refresh();
            });

        this._file = Gio.File.new_for_path(snapshotPath());
        this._watch();
        this._tick = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, TICK_SECONDS, () => {
            this._refresh();
            return GLib.SOURCE_CONTINUE;
        });
        this._refresh();
    }

    disable() {
        this._endDrag();
        if (this._sleepId)
            Gio.DBus.system.signal_unsubscribe(this._sleepId);
        this._sleepId = 0;
        this._menu?.destroy();
        this._menu = this._menuManager = null;
        if (this._tick)
            GLib.source_remove(this._tick);
        if (this._debounce)
            GLib.source_remove(this._debounce);
        this._tick = this._debounce = 0;
        this._monitor?.cancel();
        this._monitor = null;
        for (const [obj, id] of this._signals ?? [])
            obj.disconnect(id);
        this._signals = null;
        if (this._childAdded)
            this._group.disconnect(this._childAdded);
        this._childAdded = 0;
        this._actor?.destroy();
        this._actor = this._mailCard = null;
        this._settings = this._iface = this._file = this._snap = this._group = null;
    }

    _refresh() {
        this._load();
        this._render();
    }

    _watch() {
        try {
            this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this._monitor.connect('changed', () => {
                if (this._debounce)
                    GLib.source_remove(this._debounce);
                this._debounce = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
                    this._debounce = 0;
                    this._refresh();
                    return GLib.SOURCE_REMOVE;
                });
            });
        } catch (e) {
            console.warn(`iCloud Hub widget: cannot watch ${this._file.get_path()}: ${e.message}`);
        }
    }

    _load() {
        try {
            const info = this._file.query_info('time::modified', Gio.FileQueryInfoFlags.NONE, null);
            const mtime = info.get_modification_date_time()?.to_unix() ?? 0;
            if (mtime === this._mtime && this._snap)
                return;
            const [, bytes] = this._file.load_contents(null);
            this._snap = View.parse(new TextDecoder().decode(bytes));
            this._mtime = mtime;
        } catch (e) {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
                console.warn(`iCloud Hub widget: ${e.message}`);
            this._snap = null;
            this._mtime = 0;
        }
    }

    /** The desktop's own light/dark, read the same way as the hub: color-scheme, else a -dark GTK theme. */
    _systemDark() {
        const scheme = this._iface.get_string('color-scheme');
        if (scheme === 'prefer-dark')
            return true;
        return scheme === 'default' && this._iface.get_string('gtk-theme').toLowerCase().endsWith('-dark');
    }

    _strings() {
        return {...View.FALLBACK[this._snap?.lang ?? systemLang()] ?? View.FALLBACK.en, ...(this._snap?.strings ?? {})};
    }

    _appId(key) {
        return this._snap?.apps?.[key] ?? APPS[key];
    }

    _appIcon(key, size) {
        const app = Shell.AppSystem.get_default().lookup_app(this._appId(key));
        const gicon = app?.get_icon() ?? new Gio.ThemedIcon({name: key === 'mail' ? 'mail-message-new' : 'x-office-calendar'});
        return new St.Icon({gicon, icon_size: size, style_class: 'lih-app-icon'});
    }

    // ---- building the frame ----
    _render() {
        if (!this._actor)
            return;
        const size = this._settings.get_string('size');
        const v = View.present(this._snap, new Date(), size, this._systemDark());
        const dark = v ? v.dark : this._systemDark();
        let content;
        if (v) {
            content = new St.BoxLayout({style_class: 'lih-row'});
            this._mailCard = this._buildMail(v);
            content.add_child(this._mailCard);
            content.add_child(this._buildCal(v));
        } else {
            this._mailCard = null;
            content = label(this._strings().nodata, 'lih-nodata');
        }
        this._actor.set_child(content);
        this._actor.set_style_class_name(`lih-frame ${dark ? 'lih-dark' : 'lih-light'} lih-size-${size}`);
        this._position();
    }

    _header(key, title, badge) {
        const hd = new St.BoxLayout({style_class: 'lih-hd', x_expand: true});
        hd.add_child(this._appIcon(key, 18));
        hd.add_child(label(title, 'lih-title'));
        hd.add_child(new St.Widget({x_expand: true}));
        if (badge)
            hd.add_child(label(String(badge), 'lih-badge'));
        return hd;
    }

    _message(box, text) {
        const l = label(text, 'lih-f2 lih-small lih-msg');
        l.clutter_text.line_wrap = true;
        l.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        box.add_child(l);
    }

    _buildMail(v) {
        const S = v.strings, m = v.mail;
        const box = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-card lih-mail'});
        box.add_child(this._header('mail', S.mail, m.state === 'ok' ? m.unread : 0));
        if (m.state !== 'ok') {
            this._message(box, m.state === 'noapp' ? S.noapp : S.nomail);
            return box;
        }
        box.add_child(label(String(m.unread), 'lih-big'));
        box.add_child(label(S.unread, 'lih-f2 lih-tiny lih-sub'));
        for (const it of m.items) {
            const row = new St.BoxLayout({style_class: 'lih-line', x_expand: true});
            const text = label('', 'lih-small', {x_expand: true});
            text.clutter_text.set_markup(`<b>${GLib.markup_escape_text(it.from, -1)}</b> · ${
                GLib.markup_escape_text(it.subject, -1)}`);
            row.add_child(text);
            if (it.when)
                row.add_child(label(it.when, 'lih-f3 lih-tiny lih-when'));
            box.add_child(row);
        }
        return box;
    }

    _buildCal(v) {
        const S = v.strings, c = v.cal;
        const box = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-card lih-cal', x_expand: true});
        box.add_child(this._header('calendar', S.calendar, 0));
        if (c.state !== 'ok') {
            this._message(box, c.state === 'noapp' ? S.noapp : S.nocal);
        } else {
            if (c.strip) {
                const strip = new St.BoxLayout({style_class: 'lih-days', x_expand: true});
                for (const d of c.strip) {
                    const col = new St.BoxLayout({orientation: VERTICAL, x_expand: true,
                        style_class: `lih-day${d.today ? ' lih-today' : ''}`});
                    col.add_child(label(d.name, 'lih-f2 lih-tiny', {x_align: Clutter.ActorAlign.CENTER}));
                    col.add_child(label(String(d.num), 'lih-num', {x_align: Clutter.ActorAlign.CENTER}));
                    col.add_child(label(d.busy ? '•' : ' ', 'lih-accent lih-dot', {x_align: Clutter.ActorAlign.CENTER}));
                    strip.add_child(col);
                }
                box.add_child(strip);
            }
            if (!c.events.length)
                box.add_child(label(S.noevents, 'lih-f2 lih-small'));
            for (const e of c.events) {
                const row = new St.BoxLayout({style_class: 'lih-ev', x_expand: true});
                row.add_child(new St.Widget({style_class: 'lih-bar', style: `background-color: ${e.color};`,
                    y_align: Clutter.ActorAlign.CENTER}));
                row.add_child(label(e.title, 'lih-small', {x_expand: true}));
                row.add_child(label(e.when, 'lih-f3 lih-tiny lih-when'));
                box.add_child(row);
            }
        }
        box.add_child(new St.Widget({y_expand: true}));      // the footer sits at the bottom
        box.add_child(label(v.footer, `lih-f3 lih-tiny lih-foot${v.stale ? ' lih-stale' : ''}`));
        return box;
    }

    _workArea(p) {
        const lm = Main.layoutManager;
        const areas = lm.monitors.map((m, i) => lm.getWorkAreaForMonitor(i));
        return View.areaFor(p, areas, lm.primaryIndex);
    }

    _position() {
        const [, , w, h] = this._actor.get_preferred_size();
        const [x, y] = this._settings.get_value('position').deepUnpack();
        const p = View.place({x, y}, w, h, this._workArea({x, y}));
        this._actor.set_position(p.x, p.y);
    }

    // ---- right-click menu ----
    _buildMenu() {
        this._menu = new PopupMenu.PopupMenu(this._actor, 0.5, St.Side.TOP);
        this._menu.actor.add_style_class_name('lih-menu');
        Main.uiGroup.add_child(this._menu.actor);
        this._menu.actor.hide();
        this._menuManager = new PopupMenu.PopupMenuManager(this._actor);
        this._menuManager.addMenu(this._menu);
    }

    _fillMenu() {
        const S = this._strings();
        this._menu.removeAll();
        const title = new PopupMenu.PopupMenuItem(S.size, {reactive: false});
        title.label.add_style_class_name('lih-menu-title');
        this._menu.addMenuItem(title);
        const current = this._settings.get_string('size');
        for (const size of ['small', 'medium']) {
            const item = this._menu.addAction(S[size], () => this._settings.set_string('size', size));
            item.setOrnament(size === current ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NO_DOT);
        }
        this._menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._menu.addAction(S.open_mail, () => this._open('mail'));
        this._menu.addAction(S.open_cal, () => this._open('calendar'));
        this._menu.addAction(S.open_hub, () => this._open('hub'));
        this._menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._menu.addAction(S.hide, () => Main.extensionManager.disableExtension(this.uuid));
    }

    _toggleMenu() {
        if (this._menu.isOpen) {
            this._menu.close();
            return;
        }
        this._fillMenu();
        this._menu.open();
    }

    // ---- drag to move; a click opens Mail or Calendar ----
    _onPress(event) {
        const button = event.get_button();
        if (button === Clutter.BUTTON_SECONDARY) {
            this._toggleMenu();
            return Clutter.EVENT_STOP;
        }
        if (button !== Clutter.BUTTON_PRIMARY)
            return Clutter.EVENT_PROPAGATE;
        const [px, py] = event.get_coords();
        this._drag = {px, py, ax: this._actor.x, ay: this._actor.y, moved: false};
        this._grab = global.stage.grab(this._actor);
        this._dragIds = [
            this._actor.connect('motion-event', (a, e) => this._onMotion(e)),
            this._actor.connect('button-release-event', (a, e) => this._onRelease(e)),
        ];
        return Clutter.EVENT_STOP;
    }

    _onMotion(event) {
        if (!this._drag)
            return Clutter.EVENT_PROPAGATE;
        const [x, y] = event.get_coords();
        const dx = x - this._drag.px, dy = y - this._drag.py;
        if (!this._drag.moved && Math.hypot(dx, dy) < DRAG_THRESHOLD)
            return Clutter.EVENT_STOP;
        this._drag.moved = true;
        const p = View.place({x: this._drag.ax + dx, y: this._drag.ay + dy}, this._actor.width, this._actor.height,
            this._workArea({x, y}));
        this._actor.set_position(p.x, p.y);
        return Clutter.EVENT_STOP;
    }

    _onRelease(event) {
        const drag = this._drag;
        this._endDrag();
        if (!drag)
            return Clutter.EVENT_PROPAGATE;
        if (drag.moved) {
            this._settings.set_value('position', new GLib.Variant('(ii)', [this._actor.x, this._actor.y]));
        } else {
            const [x] = event.get_coords();
            const m = this._mailCard;
            let onMail = false;
            if (m) {
                const [mx] = m.get_transformed_position();
                onMail = x < mx + m.width;
            }
            this._open(!this._snap ? 'hub' : onMail ? 'mail' : 'calendar');
        }
        return Clutter.EVENT_STOP;
    }

    _endDrag() {
        for (const id of this._dragIds ?? [])
            this._actor?.disconnect(id);
        this._dragIds = null;
        this._grab?.dismiss();
        this._grab = null;
        this._drag = null;
    }

    _open(key) {
        const sys = Shell.AppSystem.get_default();
        const app = sys.lookup_app(this._appId(key)) ?? sys.lookup_app(APPS.hub);
        if (app)
            app.activate();
        else
            Main.notify('Linux iCloud Hub', 'linux-icloud-hub is not installed');
    }
}

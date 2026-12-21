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
const MAIL_START_SECONDS = 20;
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
        this._day = null;             // the clicked day of the strip (View.dayKey), or null
        this._pressed = null;         // what the field under the pointer does, set on press
        this._cancellable = new Gio.Cancellable();

        this._actor = new St.Bin({style_class: 'lih-frame', reactive: true, track_hover: true});
        this._actor.connect('button-press-event', (a, e) => this._onPress(e));
        this._actor.connect('touch-event', (a, e) => this._onTouch(e));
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
        this._cancellable?.cancel();
        this._cancellable = null;
        this._forgetMailWait();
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
        this._actor = this._pressed = this._day = null;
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
        if (this._drag) {             // not under the user's finger: once the button is released
            this._renderLater = true;
            return;
        }
        const size = this._settings.get_string('size');
        const v = View.present(this._snap, new Date(), size, this._systemDark(),
            {view: this._settings.get_string('view'), day: this._day});
        const dark = v ? v.dark : this._systemDark();
        let content;
        if (v) {
            this._day = v.cal.selected;                      // forget a day that has passed
            content = new St.BoxLayout({style_class: 'lih-row'});
            if (v.view === 'today') {
                content.add_child(this._buildToday(v));
            } else {
                if (v.view !== 'calendar')
                    content.add_child(this._buildMail(v));
                if (v.view !== 'mail')
                    content.add_child(this._buildCal(v));
            }
        } else {
            content = this._field(new St.Bin({child: label(this._strings().nodata, 'lih-nodata')}),
                () => this._open('hub'));
        }
        this._actor.set_child(content);
        this._actor.set_style_class_name(`lih-frame ${dark ? 'lih-dark' : 'lih-light'} lih-size-${size} lih-view-${v?.view ?? 'none'}`);
        this._position();
    }

    /** Makes an actor a clickable field. The press goes on to the frame, which tells a click from a drag. */
    _field(actor, action) {
        actor.reactive = true;
        actor.track_hover = true;
        actor.add_style_class_name('lih-field');
        const press = () => {
            this._pressed ??= action;                        // the innermost field wins
            return Clutter.EVENT_PROPAGATE;
        };
        actor.connect('button-press-event', press);
        actor.connect('touch-event', (a, e) =>
            e.type() === Clutter.EventType.TOUCH_BEGIN ? press() : Clutter.EVENT_PROPAGATE);
        return actor;
    }

    _header(key, title, extras = []) {
        const hd = new St.BoxLayout({style_class: 'lih-hd', x_expand: true});
        const name = new St.BoxLayout({style_class: 'lih-name', x_expand: true});
        name.add_child(this._appIcon(key, 18));
        name.add_child(label(title, 'lih-title'));
        hd.add_child(this._field(name, () => this._open(key)));
        for (const extra of extras)
            hd.add_child(extra);
        return hd;
    }

    _message(box, key, state, texts) {
        const l = label(state === 'noapp' ? texts.noapp : texts.nodata, 'lih-f2 lih-small lih-msg');
        l.clutter_text.line_wrap = true;
        l.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        box.add_child(this._field(new St.Bin({child: l, x_align: Clutter.ActorAlign.START}),
            () => this._open(state === 'noapp' ? 'hub' : key)));
    }

    _footer(box, v) {
        box.add_child(new St.Widget({y_expand: true}));      // the footer sits at the bottom
        box.add_child(label(v.footer, `lih-f3 lih-tiny lih-foot${v.stale ? ' lih-stale' : ''}`));
    }

    _eventRow(e) {
        const row = new St.BoxLayout({style_class: 'lih-ev', x_expand: true});
        row.add_child(new St.Widget({style_class: 'lih-bar', style: `background-color: ${e.color};`,
            y_align: Clutter.ActorAlign.CENTER}));
        row.add_child(label(e.title, 'lih-small', {x_expand: true}));
        row.add_child(label(e.when, 'lih-f3 lih-tiny lih-when'));
        return this._field(row, () => this._open('calendar'));
    }

    /** The events, always `slots` lines high. */
    _eventList(box, events, slots, empty) {
        for (const e of events)
            box.add_child(this._eventRow(e));
        for (let i = events.length; i < slots; i++) {
            const row = new St.BoxLayout({style_class: 'lih-ev', x_expand: true});
            row.add_child(label(i === 0 ? empty : ' ', 'lih-f2 lih-small'));
            box.add_child(row);
        }
    }

    _buildMail(v) {
        const S = v.strings, m = v.mail;
        const box = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-card lih-mail'});
        const extras = [];
        if (m.state === 'ok') {
            if (m.unread)
                extras.push(label(String(m.unread), 'lih-badge'));
            extras.push(this._field(new St.Bin({style_class: 'lih-pen', y_align: Clutter.ActorAlign.CENTER,
                child: new St.Icon({icon_name: 'document-edit-symbolic', icon_size: 13})}), () => this._compose()));
        }
        box.add_child(this._header('mail', S.mail, extras));
        if (m.state !== 'ok') {
            this._message(box, 'mail', m.state, {noapp: S.noapp, nodata: S.nomail});
        } else {
            const count = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-count'});
            count.add_child(label(String(m.unread), 'lih-big'));
            count.add_child(label(S.unread, 'lih-f2 lih-tiny lih-sub'));
            box.add_child(this._field(count, () => this._open('mail')));
            for (const it of m.items) {
                const row = new St.BoxLayout({style_class: 'lih-line', x_expand: true});
                const text = label('', 'lih-small', {x_expand: true});
                text.clutter_text.set_markup(`<b>${GLib.markup_escape_text(it.from, -1)}</b> · ${
                    GLib.markup_escape_text(it.subject, -1)}`);
                row.add_child(text);
                if (it.when)
                    row.add_child(label(it.when, 'lih-f3 lih-tiny lih-when'));
                box.add_child(this._field(row, () => this._openMessage(it.uid)));
            }
        }
        if (v.view === 'mail')                               // else the calendar next to it has the footer
            this._footer(box, v);
        return box;
    }

    _buildStrip(days) {
        const strip = new St.BoxLayout({style_class: 'lih-days', x_expand: true});
        strip.layout_manager.homogeneous = true;
        for (const d of days) {
            const col = new St.BoxLayout({orientation: VERTICAL, x_expand: true,
                style_class: `lih-day${d.today ? ' lih-today' : ''}${d.selected ? ' lih-selected' : ''}`});
            const center = {x_align: Clutter.ActorAlign.CENTER};
            col.add_child(label(d.name, 'lih-f2 lih-tiny lih-dayname', center));
            col.add_child(label(String(d.num), 'lih-num', center));
            col.add_child(label(d.busy ? '•' : ' ', 'lih-accent lih-dot', center));
            strip.add_child(this._field(col, () => this._selectDay(d.key)));
        }
        return strip;
    }

    _buildCal(v) {
        const S = v.strings, c = v.cal;
        const box = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-card lih-cal', x_expand: true});
        const count = c.state === 'ok' && c.count && !c.heading ? [label(c.count, 'lih-f3 lih-tiny lih-total')] : [];
        box.add_child(this._header('calendar', S.calendar, count));
        if (c.state !== 'ok') {
            this._message(box, 'calendar', c.state, {noapp: S.noapp, nodata: S.nocal});
        } else {
            box.add_child(this._buildStrip(c.strip));
            if (c.heading) {
                const row = new St.BoxLayout({style_class: 'lih-heading', x_expand: true});
                row.add_child(label(c.heading, 'lih-small lih-strong'));
                row.add_child(label(c.count ? `· ${c.count}` : '', 'lih-f3 lih-tiny lih-when', {x_expand: true}));
                row.add_child(this._field(label(`× ${S.upcoming}`, 'lih-accent lih-small lih-back'),
                    () => this._selectDay(null)));
                box.add_child(row);
            }
            this._eventList(box, c.events, c.slots, c.empty);
        }
        this._footer(box, v);
        return box;
    }

    /** One card: what is left of today, and the unread mail in one line. */
    _buildToday(v) {
        const S = v.strings, t = v.today;
        const box = new St.BoxLayout({orientation: VERTICAL, style_class: 'lih-card lih-day-card'});
        box.add_child(this._header('calendar', t.title,
            v.cal.state === 'ok' && t.count ? [label(t.count, 'lih-f3 lih-tiny lih-total')] : []));
        if (v.cal.state !== 'ok')
            this._message(box, 'calendar', v.cal.state, {noapp: S.noapp, nodata: S.nocal});
        else
            this._eventList(box, t.events, 1, t.empty);
        if (v.mail.state === 'ok') {
            const row = new St.BoxLayout({style_class: 'lih-mailrow', x_expand: true});
            row.add_child(this._appIcon('mail', 16));
            row.add_child(label(t.unread, 'lih-small lih-strong'));
            row.add_child(label(t.senders ? `· ${t.senders}` : '', 'lih-f2 lih-small', {x_expand: true}));
            box.add_child(this._field(row, () => this._open('mail')));
        } else {
            this._message(box, 'mail', v.mail.state, {noapp: `${S.mail}: ${S.noapp}`, nodata: S.nomail});
        }
        this._footer(box, v);
        return box;
    }

    /** Shows one day's events; the same day again (or null) goes back to the upcoming ones. */
    _selectDay(key) {
        this._day = key === this._day ? null : key;
        this._render();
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
        // folded: two open lists would push "Hide widget" off a small screen
        const choice = (title, key, options) => {
            const current = this._settings.get_string(key);
            const item = new PopupMenu.PopupSubMenuMenuItem(
                `${title}: ${options.find(([value]) => value === current)?.[1] ?? ''}`);
            for (const [value, text] of options) {
                item.menu.addAction(text, () => this._settings.set_string(key, value))
                    .setOrnament(value === current ? PopupMenu.Ornament.DOT : PopupMenu.Ornament.NO_DOT);
            }
            this._menu.addMenuItem(item);
        };
        choice(S.view, 'view', Object.entries(View.VIEWS).map(([value, name]) => [value, S[name]]));
        choice(S.size, 'size', ['small', 'medium'].map(value => [value, S[value]]));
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

    // ---- drag to move from anywhere; a press released in place is a click on the field under it ----
    _onPress(event) {
        const action = this._pressed;
        this._pressed = null;
        const button = event.get_button();
        if (button === Clutter.BUTTON_SECONDARY) {
            this._endDrag();
            this._toggleMenu();
            return Clutter.EVENT_STOP;
        }
        if (button !== Clutter.BUTTON_PRIMARY)
            return Clutter.EVENT_PROPAGATE;
        this._startDrag(event, action, [
            ['motion-event', e => this._onMotion(e)],
            ['button-release-event', e => this._onRelease(e)],
        ]);
        return Clutter.EVENT_STOP;
    }

    _onTouch(event) {
        const type = event.type();
        if (type === Clutter.EventType.TOUCH_BEGIN) {
            const action = this._pressed;
            this._pressed = null;
            if (!this._drag) {                               // a second finger changes nothing
                this._startDrag(event, action, []);
                this._drag.finger = event.get_event_sequence().get_slot();
            }
            return Clutter.EVENT_STOP;
        }
        if (!this._drag || this._drag.finger !== event.get_event_sequence()?.get_slot())
            return Clutter.EVENT_PROPAGATE;
        if (type === Clutter.EventType.TOUCH_UPDATE)
            return this._onMotion(event);
        if (type === Clutter.EventType.TOUCH_END)
            return this._onRelease(event);
        this._endDrag();
        this._position();
        return Clutter.EVENT_STOP;
    }

    _startDrag(event, action, handlers) {
        this._endDrag();
        const [px, py] = event.get_coords();
        this._drag = {px, py, ax: this._actor.x, ay: this._actor.y, moved: false, action};
        this._grab = global.stage.grab(this._actor);
        this._dragIds = handlers.map(([signal, fn]) => this._actor.connect(signal, (a, e) => fn(e)));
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

    _onRelease() {
        const drag = this._drag;
        if (!drag)
            return Clutter.EVENT_PROPAGATE;
        if (drag.moved)
            this._settings.set_value('position', new GLib.Variant('(ii)', [this._actor.x, this._actor.y]));
        this._endDrag();
        if (!drag.moved)
            drag.action?.();
        return Clutter.EVENT_STOP;
    }

    _endDrag() {
        for (const id of this._dragIds ?? [])
            this._actor?.disconnect(id);
        this._dragIds = null;
        this._grab?.dismiss();
        this._grab = null;
        this._drag = null;
        if (this._renderLater) {
            this._renderLater = false;
            this._render();
        }
    }

    // ---- opening the apps ----
    _app(key) {
        return Shell.AppSystem.get_default().lookup_app(this._appId(key));
    }

    /** Mail's own "New Message" launcher action. */
    _compose() {
        const app = this._app('mail');
        if (app?.get_app_info()?.list_actions().includes('compose'))
            app.launch_action('compose', 0, -1);
        else
            this._open('mail');
    }

    /** Opens one message of the Inbox, with the action Mail has for its own notifications. */
    _openMessage(uid) {
        const app = this._app('mail');
        if (!app || !uid) {
            this._open('mail');
            return;
        }
        this._forgetMailWait();
        const name = app.get_id().replace(/\.desktop$/, '');
        const show = () => app.activate_action('open-message',
            new GLib.Variant('av', [new GLib.Variant('(su)', ['INBOX', uid])]), 0, -1, this._cancellable);
        show().catch(() => {
            if (!this._actor)
                return;
            // Mail is not running (or is too old for this): start it, then ask once it is there
            app.activate();
            this._mailWatch = Gio.bus_watch_name(Gio.BusType.SESSION, name, Gio.BusNameWatcherFlags.NONE, () => {
                this._forgetMailWait();
                show().catch(e => console.debug(`iCloud Hub widget: open-message: ${e.message}`));
            }, null);
            this._mailTimeout = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, MAIL_START_SECONDS, () => {
                this._mailTimeout = 0;
                this._forgetMailWait();
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    _forgetMailWait() {
        if (this._mailWatch)
            Gio.bus_unwatch_name(this._mailWatch);
        if (this._mailTimeout)
            GLib.source_remove(this._mailTimeout);
        this._mailWatch = this._mailTimeout = 0;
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

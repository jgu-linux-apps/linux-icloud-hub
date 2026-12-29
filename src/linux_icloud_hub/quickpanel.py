"""Quick panel opened by a click on the tray icon: app tiles in 3 rows, each with the app icon and a preview.

GNOME's tray menu (DBusMenu) can only show text, so the tiles live in a small window of their own.
Wayland does not let an app place a window next to the tray, so GNOME centres it; it closes on Esc,
when it loses focus, or after a tile is used.
"""

from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

from . import APP_NAME, catalog, system  # noqa: E402
from .i18n import _  # noqa: E402
from .today import badge, clear, label  # noqa: E402


class QuickTile(Gtk.Box):
    def __init__(self, panel, info, title, fallback=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.panel = panel
        self.info = info
        self.add_css_class("aio-tile")
        self.add_css_class("aio-qtile")
        self.set_size_request(176, 132)
        head = Gtk.Box(spacing=8)
        self.icon = Gtk.Image(pixel_size=36)
        head.append(self.icon)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
        col.append(label(title, ("aio-tile-title",)))
        self.sub = label("", ("aio-dim", "aio-small"))
        self.sub.set_max_width_chars(18)
        col.append(self.sub)
        head.append(col)
        self.extra = Gtk.Box(valign=Gtk.Align.START)
        head.append(self.extra)
        self.append(head)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, vexpand=True)
        self.append(self.body)
        self.fallback = fallback
        click = Gtk.GestureClick()
        click.connect("released", self._clicked)
        self.add_controller(click)
        self.installed = False

    def refresh_icon(self):
        info = self.info
        self.installed = bool(info and info.desktop_id and system.app_info(info.desktop_id))
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        if info and self.installed and info.icon and theme.has_icon(info.icon):
            self.icon.set_from_icon_name(info.icon)
        else:
            self.icon.set_from_icon_name(self.fallback or (info.fallback_icon if info else "application-x-executable"))
        self.set_cursor(Gdk.Cursor.new_from_name("pointer"))

    def _clicked(self, *_a):
        info = self.info
        if info is None:
            return
        if info.key == "hub":
            self.panel.app.show_page("apps")
        elif self.installed:
            system.launch(info.desktop_id)
        else:
            self.panel.app.show_page("apps", install=info.key)
        self.panel.close_panel()

    def set_badge(self, n):
        clear(self.extra)
        b = badge(n)
        if b is not None:
            self.extra.append(b)

    def lines(self, rows):
        clear(self.body)
        for text in rows[:2]:
            lb = Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=22)
            lb.add_css_class("aio-small")
            self.body.append(lb)


class QuickPanel(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.app = app
        self.set_hide_on_close(True)
        self.set_default_size(720, 510)
        self.add_css_class("aio-quick")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header = Adw.HeaderBar()
        title = Gtk.Box(spacing=8)
        title.append(Gtk.Image(icon_name=app.get_application_id(), pixel_size=20))
        self.title_lb = label(APP_NAME, ("aio-tile-title",))
        title.append(self.title_lb)
        header.set_title_widget(title)
        search = Gtk.Button(icon_name="system-search-symbolic", tooltip_text=_("Search everything (Ctrl+K)"))
        search.connect("clicked", lambda *_: (self.close_panel(), app.show_search()))
        header.pack_start(search)
        openw = Gtk.Button(label=_("Open Hub"))
        openw.add_css_class("flat")
        openw.connect("clicked", lambda *_: (self.close_panel(), app.show_window()))
        header.pack_end(openw)
        box.append(header)

        grid = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True, row_homogeneous=True,
                        margin_top=12, margin_bottom=14, margin_start=14, margin_end=14)
        A = catalog.by_key
        self.t = {
            "mail": QuickTile(self, A("mail"), _("Mail")),
            "calendar": QuickTile(self, A("calendar"), _("Calendar")),
            "messages": QuickTile(self, A("messages"), _("Messages")),
            "calls": QuickTile(self, A("calls"), _("Calls")),
            "photos": QuickTile(self, A("photos"), _("Photos")),
            "music": QuickTile(self, A("music"), "Apple Music"),
            "notes": QuickTile(self, A("notes"), "iCloud Notes"),
            "drive": QuickTile(self, A("drive"), "iCloud Drive"),
            "hub": QuickTile(self, catalog.hub(), _("Apps"), fallback="system-software-install-symbolic"),
        }
        order = ["mail", "calendar", "messages", "calls", "photos", "music", "notes", "drive", "hub"]
        for i, k in enumerate(order):
            grid.attach(self.t[k], i % 3, i // 3, 1, 1)
        box.append(grid)
        self.set_content(box)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda c, kv, *_: (self.close_panel(), True)[1] if kv == Gdk.KEY_Escape else False)
        self.add_controller(keys)
        self.connect("notify::is-active", self._focus_changed)
        self._was_active = False

    def _focus_changed(self, *_a):
        if self.is_active():
            self._was_active = True
        elif self._was_active and self.get_visible():
            self.close_panel()

    def close_panel(self):
        self._was_active = False
        self.set_visible(False)

    def toggle(self):
        if self.get_visible():
            self.close_panel()
            return
        self.fill(self.app.glance or {})
        self.present()
        self.app.win.today.refresh()      # fresh numbers arrive through on_glance -> fill

    # ------------------------------------------------------------ previews
    def fill(self, d):
        for t in self.t.values():
            t.refresh_icon()
        t = self.t["mail"]
        m = d.get("mail")
        if not t.installed:
            self._not_installed(t)
        elif m:
            t.sub.set_text(_("%d unread") % m["unread"] if m["unread"] else _("No unread mail"))
            t.set_badge(m["unread"])
            t.lines(["%s · %s" % (i["from"], i["subject"]) for i in m["items"]])
        else:
            t.sub.set_text(_("Not signed in"))
            t.lines([])

        t = self.t["calendar"]
        c = d.get("cal")
        if not t.installed:
            self._not_installed(t)
        elif c:
            today = datetime.now().date()
            n = sum(1 for e in c["events"] if datetime.fromtimestamp(e["start"]).date() == today)
            t.sub.set_text(_("Today: %d event(s)") % n if n else _("Nothing today"))
            t.lines(["%s · %s" % (system.event_when(e), e["title"]) for e in c["events"]])
        else:
            t.sub.set_text(_("Not signed in"))
            t.lines([])

        t = self.t["messages"]
        g = d.get("msg")
        if not t.installed:
            self._not_installed(t)
        elif g:
            t.sub.set_text(_("%d unread") % g["unread"] if g["unread"] else _("via iPhone · Bluetooth"))
            t.set_badge(g["unread"])
            t.lines(["%s: %s" % (i["who"], i["text"].replace("\n", " ")) for i in g["items"]])
        else:
            t.sub.set_text(_("iPhone not paired"))
            t.lines([])

        t = self.t["calls"]
        k = d.get("calls")
        if not t.installed:
            self._not_installed(t)
        elif k:
            t.sub.set_text(_("%d missed") % k["missed"] if k["missed"] else _("No missed calls"))
            t.set_badge(k["missed"])
            arrows = {"missed": "⤺", "received": "↙", "dialed": "↗"}
            t.lines(["%s %s · %s" % (arrows.get(i["type"], ""), i["who"], system.when(i["time"])) for i in k["items"]])
        else:
            t.sub.set_text(_("iPhone not paired"))
            t.lines([])

        t = self.t["photos"]
        p = d.get("photos")
        if not t.installed:
            self._not_installed(t)
        else:
            t.sub.set_text(_("Latest photos"))
            clear(t.body)
            row = Gtk.Box(spacing=4, homogeneous=True, vexpand=True)
            for path in (p or {}).get("thumbs", [])[:4]:
                try:
                    tex = Gdk.Texture.new_from_filename(path)
                except GLib.Error:
                    continue
                pic = Gtk.Picture.new_for_paintable(tex)
                pic.set_content_fit(Gtk.ContentFit.COVER)
                pic.set_can_shrink(True)
                pic.set_size_request(34, 46)
                pic.set_hexpand(False)
                pic.add_css_class("aio-thumb")
                pic.set_overflow(Gtk.Overflow.HIDDEN)
                row.append(pic)
            t.body.append(row)

        t = self.t["music"]
        if not t.installed:
            self._not_installed(t)
        else:
            st = self.app.win.today.music.state()
            if st and st["title"]:
                t.sub.set_text(_("Playing") if st["playing"] else _("Paused"))
                t.lines([st["title"], st["artist"]])
                clear(t.extra)
                b = Gtk.Button(icon_name="media-playback-pause-symbolic" if st["playing"] else
                               "media-playback-start-symbolic", valign=Gtk.Align.START)
                b.add_css_class("circular")
                b.add_css_class("flat")
                b.connect("clicked", lambda *_: self.app.win.today.music.call("PlayPause"))
                t.extra.append(b)
            else:
                last = d.get("music_last")
                t.sub.set_text(_("Not playing"))
                t.lines([_("Last: %s – %s") % (last["title"], last["artist"])] if last else [])

        t = self.t["notes"]
        if not t.installed:
            self._not_installed(t)
        else:                       # Notes keeps no local data to preview
            t.sub.set_text(_("Notes in iCloud"))
            t.set_badge(0)
            t.lines([_("Click to open")])

        t = self.t["drive"]
        if not t.installed:
            self._not_installed(t)
        else:                       # no preview: opening files in the mounted folder downloads them
            t.sub.set_text(_("Files in iCloud"))
            t.set_badge(0)
            t.lines([_("Click to open")])

        t = self.t["hub"]
        n = self.app.updates_count()
        t.set_badge(n)
        t.sub.set_text(_("Updates available: %d") % n if n else _("All apps are up to date."))
        when = getattr(self.app, "last_check_text", "")
        t.lines([_("Install and update"), when] if when else [_("Install and update")])

    def _not_installed(self, t):
        t.sub.set_text(_("Not installed"))
        t.set_badge(0)
        t.lines([_("Click to install from GitHub")])

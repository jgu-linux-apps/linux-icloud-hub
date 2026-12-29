"""The "Today" dashboard: one tile per app, filled from the apps' local data."""

import threading
from datetime import datetime, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

from . import catalog, sources, system  # noqa: E402
from .i18n import _  # noqa: E402


def label(text="", css=(), xalign=0.0, ellipsize=True, wrap=False, lines=1):
    lb = Gtk.Label(label=text, xalign=xalign)
    for c in css:
        lb.add_css_class(c)
    if ellipsize:
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    if wrap:
        lb.set_wrap(True)
        lb.set_lines(lines)
    return lb


def clear(box):
    child = box.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        box.remove(child)
        child = nxt


class Tile(Gtk.Box):
    """Clickable card: header (icon, title, extra) + body."""

    def __init__(self, app, info, title):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.app = app
        self.info = info
        self.add_css_class("aio-tile")
        self.set_cursor(Gdk.Cursor.new_from_name("pointer"))
        head = Gtk.Box(spacing=9)
        self.icon = Gtk.Image(pixel_size=22)
        head.append(self.icon)
        head.append(label(title, ("aio-tile-title",)))
        self.extra = Gtk.Box(hexpand=True, halign=Gtk.Align.END)
        head.append(self.extra)
        self.append(head)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, vexpand=True)
        self.append(self.body)
        click = Gtk.GestureClick()
        click.connect("released", self._clicked)
        self.add_controller(click)
        self.installed = False
        self.update_icon()

    def update_icon(self):
        self.installed = bool(self.info and self.info.desktop_id and system.app_info(self.info.desktop_id))
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        if self.installed and theme.has_icon(self.info.icon):
            self.icon.set_from_icon_name(self.info.icon)
        else:
            self.icon.set_from_icon_name(self.info.fallback_icon if self.info else "application-x-executable")

    def _clicked(self, gesture, n, x, y):
        if self.info is None:
            return
        if self.installed:
            system.launch(self.info.desktop_id)
        else:
            self.app.show_page("apps")

    def set_extra(self, widget):
        clear(self.extra)
        if widget is not None:
            self.extra.append(widget)

    def not_installed(self):
        clear(self.body)
        self.set_extra(None)
        self.body.append(label(_("Not installed"), ("aio-dim",)))
        self.body.append(label(self.info.desc, ("aio-dim", "aio-small"), wrap=True, lines=2))
        busy = self.app.install_busy(self.info.key)
        b = Gtk.Button(label=_("Installing…") if busy else _("Install"), halign=Gtk.Align.START,
                       sensitive=not busy, margin_top=8)
        b.add_css_class("suggested-action")
        b.add_css_class("pill")
        b.set_tooltip_text(_("Downloads the latest version from GitHub and installs it"))

        def go(btn):
            btn.set_label(_("Installing…"))
            btn.set_sensitive(False)
            self.app.install_app(self.info.key)
        b.connect("clicked", go)
        self.body.append(b)

    def empty(self, text):
        clear(self.body)
        self.body.append(label(text, ("aio-dim",), wrap=True, lines=3, ellipsize=True))

    def line(self, bold, rest, right=""):
        row = Gtk.Box(spacing=6)
        row.add_css_class("aio-line")
        lb = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        lb.set_markup("<b>%s</b>%s" % (GLib.markup_escape_text(bold),
                                        (" · " + GLib.markup_escape_text(rest)) if rest else ""))
        row.append(lb)
        if right:
            row.append(label(right, ("aio-dim", "aio-small"), ellipsize=False))
        self.body.append(row)


def badge(n):
    if not n:
        return None
    b = label(str(n) if n < 1000 else "999+", ("aio-badge",), xalign=0.5, ellipsize=False)
    b.set_valign(Gtk.Align.CENTER)
    return b


class TodayPage(Gtk.ScrolledWindow):
    def __init__(self, app):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.app = app
        self._busy = False
        clamp = Adw.Clamp(maximum_size=1240, tightening_threshold=900)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=22, margin_bottom=24,
                        margin_start=24, margin_end=24)
        clamp.set_child(outer)
        self.set_child(clamp)

        top = Gtk.Box(spacing=12)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True)
        self.date_lb = label("", ("aio-dim",))
        self.greet_lb = Gtk.Label(xalign=0)
        self.greet_lb.add_css_class("aio-greet")
        left.append(self.date_lb)
        left.append(self.greet_lb)
        top.append(left)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, valign=Gtk.Align.END)
        status = Gtk.Box(spacing=2, halign=Gtk.Align.END)
        self.status_lb = Gtk.Label(xalign=1)
        self.status_lb.add_css_class("aio-dim")
        self.status_lb.add_css_class("aio-small")
        status.append(self.status_lb)
        self.phone_btn = Gtk.Button()
        self.phone_btn.add_css_class("flat")
        self.phone_btn.add_css_class("aio-phone")
        self.phone_btn.set_tooltip_text(_("How to connect the iPhone"))
        self.phone_pop = Gtk.Popover(position=Gtk.PositionType.BOTTOM)
        self.phone_pop.set_parent(self.phone_btn)
        self.phone_btn.connect("clicked", lambda *_: (self._fill_phone_pop(), self.phone_pop.popup()))
        status.append(self.phone_btn)
        right.append(status)
        self.upd_btn = Gtk.Button(halign=Gtk.Align.END)
        self.upd_btn.add_css_class("aio-upd")
        self.upd_btn.connect("clicked", self._upd_clicked)
        right.append(self.upd_btn)
        top.append(right)
        outer.append(top)

        grid = Gtk.Grid(column_spacing=14, row_spacing=14, column_homogeneous=True)
        outer.append(grid)
        A = catalog.by_key
        self.t_mail = Tile(app, A("mail"), _("Mail"))
        self.t_cal = Tile(app, A("calendar"), _("Calendar"))
        self.t_msg = Tile(app, A("messages"), _("Messages"))
        self.t_photos = Tile(app, A("photos"), _("Photos"))
        self.t_calls = Tile(app, A("calls"), _("Calls"))
        self.t_notes = Tile(app, A("notes"), "iCloud Notes")
        self.t_music = Tile(app, A("music"), "Apple Music")
        self.t_drive = Tile(app, A("drive"), "iCloud Drive")
        for t in (self.t_mail, self.t_cal, self.t_msg):
            t.set_size_request(-1, 250)
        for t in (self.t_photos, self.t_calls, self.t_notes):
            t.set_size_request(-1, 150)
        grid.attach(self.t_mail, 0, 0, 1, 1)
        grid.attach(self.t_cal, 1, 0, 2, 1)
        grid.attach(self.t_msg, 3, 0, 1, 1)
        grid.attach(self.t_photos, 0, 1, 2, 1)
        grid.attach(self.t_calls, 2, 1, 1, 1)
        grid.attach(self.t_notes, 3, 1, 1, 1)
        grid.attach(self.t_music, 0, 2, 2, 1)
        grid.attach(self.t_drive, 2, 2, 2, 1)

        self.music = system.Music(lambda: GLib.idle_add(self._render_music))
        self.data = {}

    # ------------------------------------------------------------ refresh
    def refresh(self):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._collect, daemon=True).start()

    def _collect(self):
        d = {}
        for key, fn in (("mail", sources.mail_summary), ("cal", sources.calendar_summary),
                        ("msg", sources.messages_summary), ("calls", sources.calls_summary),
                        ("photos", sources.photos_summary), ("music_last", sources.music_last_played),
                        ("iphone", system.iphone_connected), ("account", sources.mail_account),
                        ("name", sources.display_name)):
            try:
                d[key] = fn()
            except Exception:   # a broken cache of one app must not break the dashboard
                d[key] = None
        GLib.idle_add(self._apply, d)

    def _apply(self, d):
        self._busy = False
        self.data = d
        now = datetime.now()
        self.date_lb.set_text(system.long_date(now))
        name = (d.get("name") or "").split(" ")[0]
        g = GLib.markup_escape_text(system.greeting())
        if name:
            g += ", <span font_weight='bold' foreground='%s'>%s</span>" % (
                "#22d3ee" if Adw.StyleManager.get_default().get_dark() else "#6d4dff", GLib.markup_escape_text(name))
        self.greet_lb.set_markup(g)
        for t in (self.t_mail, self.t_cal, self.t_msg, self.t_photos, self.t_calls, self.t_notes, self.t_music,
                  self.t_drive):
            t.update_icon()
        self._render_mail(d.get("mail"))
        self._render_cal(d.get("cal"))
        self._render_msg(d.get("msg"))
        self._render_photos(d.get("photos"))
        self._render_calls(d.get("calls"))
        self._render_notes()
        self._render_drive()
        self._render_music()
        self.status_lb.set_text(("☁ %s  · " % d["account"]) if d.get("account") else "")
        self.status_lb.set_visible(bool(d.get("account")))
        self._iphone = d.get("iphone")
        self.phone_btn.set_label(("📱 " + d["iphone"]) if d.get("iphone") else _("📱 iPhone not connected"))
        self.update_button()
        self.app.on_glance(d)
        return False

    # ------------------------------------------------------------ iPhone help
    def _fill_phone_pop(self):
        """Small, calm help card: what is wrong, four short steps, two small buttons."""
        def text(t, cls=(), chars=34):
            lb = Gtk.Label(label=t, xalign=0, wrap=True, max_width_chars=chars, width_chars=chars)
            lb.set_wrap_mode(2)   # WORD_CHAR
            for c in cls:
                lb.add_css_class(c)
            return lb

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=14, margin_bottom=12,
                      margin_start=14, margin_end=14)
        box.add_css_class("aio-pop")
        head = Gtk.Box(spacing=10)
        ic = Gtk.Image(icon_name="phone-apple-iphone-symbolic" if Gtk.IconTheme.get_for_display(
            Gdk.Display.get_default()).has_icon("phone-apple-iphone-symbolic") else "phone-symbolic", pixel_size=18)
        ic.add_css_class("aio-pop-icon")
        ic.set_valign(Gtk.Align.START)
        head.append(ic)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        head.append(col)
        box.append(head)

        if self._iphone:
            col.append(text(_("%s is connected") % self._iphone, ("aio-pop-title",), 30))
            col.append(text(_("Messages and Calls use it over Bluetooth. Nothing else to do."), ("aio-pop-sub",), 30))
            self.phone_pop.set_child(box)
            return
        powered = system.bluetooth_powered()
        paired = system.iphone_paired()
        col.append(text(_("Connect your iPhone"), ("aio-pop-title",), 30))
        if powered is False:
            hint = _("Bluetooth is off on this computer. Turn it on first.")
        elif paired:
            hint = _("%s is paired but not connected. Unlock it, keep Bluetooth on and press Connect.") % paired[1]
        else:
            hint = _("Your iPhone is not paired with this computer yet.")
        col.append(text(hint, ("aio-pop-sub",), 30))

        if not paired:
            steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7, margin_top=2)
            for n, st in enumerate((
                    _("iPhone: Settings → Bluetooth on, phone unlocked and near."),
                    _("Here: Settings → Bluetooth, choose the iPhone, confirm the code."),
                    _("iPhone: ⓘ next to this computer → Show Notifications and Sync Contacts on."),
                    _("Open Messages or Calls once: then it connects by itself.")), 1):
                r = Gtk.Box(spacing=9)
                num = Gtk.Label(label=str(n), valign=Gtk.Align.START)
                num.add_css_class("aio-step")
                r.append(num)
                r.append(text(st, ("aio-pop-step",), 32))
                steps.append(r)
            box.append(steps)

        row = Gtk.Box(spacing=6, halign=Gtk.Align.END, margin_top=2)
        bt = Gtk.Button(label=_("Bluetooth settings"))
        bt.add_css_class("aio-pop-btn")
        bt.connect("clicked", lambda *_: (self.phone_pop.popdown(), system.open_bluetooth_settings()))
        row.append(bt)
        if paired:
            cb = Gtk.Button(label=_("Connect"))
            cb.add_css_class("aio-pop-btn")
            cb.add_css_class("suggested-action")

            def connect(btn):
                btn.set_sensitive(False)
                btn.set_label(_("Connecting…"))

                def done(ok, msg):
                    if ok:
                        self.phone_pop.popdown()
                        self.app.toast(_("%s connected") % paired[1])
                        self.refresh()
                    else:
                        btn.set_sensitive(True)
                        btn.set_label(_("Connect"))
                        self.app.toast(_("Could not connect: %s") % msg)
                system.iphone_connect(paired[0], done)
            cb.connect("clicked", connect)
            row.append(cb)
        box.append(row)
        self.phone_pop.set_child(box)

    def update_button(self):
        n = self.app.updates_count()
        b = self.upd_btn
        if n:
            b.set_label(_("Updates available: %d") % n)
            b.add_css_class("suggested-action")
        else:
            when = getattr(self.app, "last_check_text", "")
            b.set_label(_("Check for updates") + (" · " + when if when else ""))
            b.remove_css_class("suggested-action")

    def _upd_clicked(self, _b):
        if self.app.updates_count():
            self.app.show_page("apps")
        else:
            self.upd_btn.set_label(_("Checking GitHub…"))
            self.app.check_updates()

    def _render_mail(self, m):
        t = self.t_mail
        if not t.installed:
            return t.not_installed()
        if m is None:
            return t.empty(_("Open Mail once and sign in to see your inbox here."))
        clear(t.body)
        t.set_extra(badge(m["unread"]))
        t.body.append(label(str(m["unread"]), ("aio-big",)))
        t.body.append(label(_("unread in Inbox"), ("aio-dim", "aio-small")))
        sp = Gtk.Box(margin_top=6)
        t.body.append(sp)
        for it in m["items"]:
            t.line(it["from"], it["subject"], system.when(it["time"]))

    def _render_cal(self, c):
        t = self.t_cal
        if not t.installed:
            return t.not_installed()
        if c is None:
            return t.empty(_("Open Calendar once and sign in to see your events here."))
        clear(t.body)
        strip = Gtk.Box(homogeneous=True, spacing=4, margin_bottom=6)
        today = datetime.now().date()
        busy = {datetime.fromtimestamp(e["start"]).date() for e in c["events"]}
        for i in range(7):
            d = today + timedelta(days=i)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            col.add_css_class("aio-day")
            if i == 0:
                col.add_css_class("today")
            col.append(label(system.day_short(d), ("aio-dim", "aio-small"), xalign=0.5))
            num = label(str(d.day), xalign=0.5)
            num.set_markup("<b>%d</b>" % d.day)
            col.append(num)
            col.append(label("•" if d in busy else " ", ("accent",), xalign=0.5))
            strip.append(col)
        t.body.append(strip)
        if not c["events"]:
            t.body.append(label(_("No events in the next 7 days"), ("aio-dim",)))
        for e in c["events"][:4]:
            row = Gtk.Box(spacing=8)
            row.add_css_class("aio-line")
            bar = Gtk.Box()
            bar.add_css_class("aio-bar")
            prov = Gtk.CssProvider()
            css = ".aio-bar { background-color: %s; }" % _safe_color(e["color"])
            if hasattr(prov, "load_from_string"):
                prov.load_from_string(css)
            else:
                prov.load_from_data(css, -1)
            bar.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            row.append(bar)
            row.append(_hlabel(e["title"] or _("(no title)")))
            row.append(label(system.event_when(e), ("aio-dim", "aio-small"), ellipsize=False))
            t.body.append(row)

    def _render_msg(self, m):
        t = self.t_msg
        if not t.installed:
            return t.not_installed()
        if m is None:
            return t.empty(_("Pair your iPhone in Linux iMessage to see messages here."))
        clear(t.body)
        t.set_extra(badge(m["unread"]))
        for it in m["items"]:
            t.line(it["who"], ("↗ " if it["outgoing"] else "") + it["text"].replace("\n", " "),
                   system.when(it["time"]))
        t.body.append(label(_("via iPhone · Bluetooth"), ("aio-dim", "aio-small"), xalign=0))

    def _render_photos(self, p):
        t = self.t_photos
        if not t.installed:
            return t.not_installed()
        if not p or not p["thumbs"]:
            return t.empty(_("Open Photos once to see your latest photos here."))
        clear(t.body)
        row = Gtk.Box(spacing=6, homogeneous=True, vexpand=True)
        for path in p["thumbs"]:
            try:
                tex = Gdk.Texture.new_from_filename(path)
            except GLib.Error:
                continue
            pic = Gtk.Picture.new_for_paintable(tex)
            pic.set_content_fit(Gtk.ContentFit.COVER)
            pic.set_size_request(64, 80)
            pic.add_css_class("aio-thumb")
            pic.set_overflow(Gtk.Overflow.HIDDEN)
            row.append(pic)
        t.body.append(row)

    def _render_calls(self, c):
        t = self.t_calls
        if not t.installed:
            return t.not_installed()
        if c is None:
            return t.empty(_("Pair your iPhone in Linux iPhone Calls."))
        clear(t.body)
        t.set_extra(badge(c["missed"]))
        arrows = {"missed": "⤺", "received": "↙", "dialed": "↗"}
        for it in c["items"]:
            t.line(arrows.get(it["type"], "") + " " + it["who"], "", system.when(it["time"]))

    def _render_notes(self):
        """Notes keeps nothing readable on disk (only WebKit's cache and its cookies; the notes stay in
        iCloud), so the tile has no preview: one short line and an Open button."""
        self._render_plain(self.t_notes, _("Your notes stay in iCloud. Open the app to read and write them."))

    def _render_drive(self):
        """No preview on purpose: the hub never touches the mounted folder, because opening a file there
        downloads it from iCloud."""
        self._render_plain(self.t_drive, _("Your iCloud Drive files, view only, as a folder in Files."))

    def _render_plain(self, t, text):
        if not t.installed:
            return t.not_installed()
        clear(t.body)
        t.set_extra(None)
        t.body.append(label(text, ("aio-dim", "aio-small"), wrap=True, lines=3))
        b = Gtk.Button(label=_("Open"), halign=Gtk.Align.START, margin_top=8)
        b.add_css_class("pill")
        b.connect("clicked", lambda *_: system.launch(t.info.desktop_id))
        t.body.append(b)

    def _render_music(self):
        t = self.t_music
        if not t.installed:
            t.not_installed()
            return False
        clear(t.body)
        st = self.music.state()
        row = Gtk.Box(spacing=12, vexpand=True)
        cover = Gtk.Image(icon_name="folder-music-symbolic", pixel_size=36)
        row.append(cover)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        if st and st["title"]:
            col.append(_hlabel(st["title"], bold=True))
            col.append(label(st["artist"], ("aio-dim", "aio-small")))
        else:
            last = (self.data or {}).get("music_last")
            col.append(label(_("Not playing"), ("aio-dim",)))
            if last:
                col.append(label(_("Last: %s – %s") % (last["title"], last["artist"]), ("aio-dim", "aio-small")))
        row.append(col)
        if st:
            for icon, method in (("media-skip-backward-symbolic", "Previous"),
                                 ("media-playback-pause-symbolic" if st["playing"] else
                                  "media-playback-start-symbolic", "PlayPause"),
                                 ("media-skip-forward-symbolic", "Next")):
                b = Gtk.Button(icon_name=icon, valign=Gtk.Align.CENTER)
                b.add_css_class("circular")
                b.add_css_class("flat")
                b.connect("clicked", lambda _b, m=method: self.music.call(m))
                row.append(b)
        t.body.append(row)
        return False


def _hlabel(text, bold=False):
    lb = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
    if bold:
        lb.set_markup("<b>%s</b>" % GLib.markup_escape_text(text))
    else:
        lb.set_text(text)
    return lb


def _safe_color(c):
    import re
    return c[:7] if isinstance(c, str) and re.match(r"^#[0-9a-fA-F]{6}", c) else "#22d3ee"

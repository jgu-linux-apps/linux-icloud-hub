"""Search everything (Spotlight style): contacts, messages, mail, events, music and the apps themselves."""

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

from . import catalog, sources, system  # noqa: E402
from .i18n import _  # noqa: E402
from .today import clear, label  # noqa: E402


class ResultRow(Gtk.ListBoxRow):
    def __init__(self, icon, title, subtitle="", right="", action=None, buttons=()):
        super().__init__()
        self.action = action
        box = Gtk.Box(spacing=10, margin_top=5, margin_bottom=5, margin_start=10, margin_end=10)
        box.append(Gtk.Image(icon_name=icon, pixel_size=20))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        t = Gtk.Label(label=title, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        col.append(t)
        if subtitle:
            col.append(label(subtitle, ("aio-dim", "aio-small")))
        box.append(col)
        for b_icon, tip, cb in buttons:
            b = Gtk.Button(icon_name=b_icon, tooltip_text=tip, valign=Gtk.Align.CENTER)
            b.add_css_class("flat")
            b.add_css_class("circular")
            b.connect("clicked", lambda _b, f=cb: (f(), self.get_root().close_search()))
            box.append(b)
        if right:
            box.append(label(right, ("aio-dim", "aio-small"), ellipsize=False))
        self.set_child(box)


class SearchWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=_("Search – iCloud Hub"))
        self.app = app
        self.set_default_size(660, 480)
        self.set_hide_on_close(True)
        self._seq = 0
        self._timer = 0
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header = Adw.HeaderBar()
        self.entry = Gtk.SearchEntry(hexpand=True, placeholder_text=_("Search mail, contacts, events, messages…"))
        self.entry.add_css_class("aio-search-entry")
        header.set_title_widget(self.entry)
        box.append(header)
        sc = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.add_css_class("navigation-sidebar")
        self.list.set_header_func(self._header)
        self.list.connect("row-activated", lambda _l, row: self._activate(row))
        sc.set_child(self.list)
        box.append(sc)
        foot = label(_("↵ open   ↑↓ choose   Esc close   ·   Notes and Drive: coming soon"),
                     ("aio-dim", "aio-small"), xalign=0.5)
        foot.set_margin_top(6)
        foot.set_margin_bottom(8)
        box.append(foot)
        self.set_content(box)
        self.entry.connect("search-changed", self._changed)
        self.entry.connect("activate", lambda *_: self._activate(self.list.get_selected_row()
                                                                 or self.list.get_row_at_index(0)))
        self.entry.connect("stop-search", lambda *_: self.close_search())
        self.entry.set_key_capture_widget(self)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self._show_apps("")

    def open(self):
        self.entry.set_text("")
        self._show_apps("")
        self.present()
        self.entry.grab_focus()
        # warm up the calendar cache so the first search is quick
        threading.Thread(target=sources.calendar_summary, daemon=True).start()

    def close_search(self):
        self.set_visible(False)

    def _key(self, ctrl, keyval, code, state):
        if keyval == Gdk.KEY_Escape:
            self.close_search()
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            row = self.list.get_selected_row()
            idx = row.get_index() if row else -1
            nxt = self.list.get_row_at_index(idx + (1 if keyval == Gdk.KEY_Down else -1))
            if nxt is not None:
                self.list.select_row(nxt)
            return True
        return False

    @staticmethod
    def _header(row, before):
        grp = getattr(row, "group", None)
        if before is None or getattr(before, "group", None) != grp:
            row.set_header(label(grp.upper(), ("aio-result-head",)))
        else:
            row.set_header(None)

    def _activate(self, row):
        if row is not None and row.action:
            row.action()
            self.close_search()

    def _changed(self, *_a):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(160, self._run)

    def _run(self):
        self._timer = 0
        q = self.entry.get_text().strip()
        self._seq += 1
        seq = self._seq
        if len(q) < 2:
            self._show_apps(q)
            return False
        threading.Thread(target=self._search_thread, args=(q, seq), daemon=True).start()
        return False

    def _search_thread(self, q, seq):
        res = {}
        for key, fn in (("contacts", sources.contacts_search), ("messages", sources.messages_search),
                        ("mail", sources.mail_search), ("events", sources.calendar_search),
                        ("music", sources.music_search)):
            try:
                res[key] = fn(q)
            except Exception:
                res[key] = []
        GLib.idle_add(self._show, q, seq, res)

    # ------------------------------------------------------------ results
    def _add(self, group, row):
        row.group = group
        self.list.append(row)

    def _app_rows(self, q):
        ql = q.lower()
        for info in catalog.all_apps():
            names = (info.name + " " + info.desc).lower()
            if ql and ql not in names:
                continue
            if info.coming_soon:
                self._add(_("Apps"), ResultRow(info.fallback_icon, info.name, _("coming soon")))
                continue
            installed = system.app_info(info.desktop_id) is not None
            self._add(_("Apps"), ResultRow(
                info.icon if installed else info.fallback_icon, info.name,
                info.desc if installed else _("Not installed – install in Apps"),
                action=(lambda i=info: system.launch(i.desktop_id)) if installed else
                (lambda i=info: self.app.show_page("apps", install=i.key))))

    def _show_apps(self, q):
        clear(self.list)
        self._app_rows(q)
        self.list.select_row(self.list.get_row_at_index(0))

    def _show(self, q, seq, res):
        if seq != self._seq:
            return False
        clear(self.list)
        A = catalog.by_key
        mail, msgs, calls, cal, music = A("mail"), A("messages"), A("calls"), A("calendar"), A("music")
        for c in res["contacts"]:
            sub = " · ".join((c["phones"][:1] or []) + (c["mails"][:1] or []))
            btns = []
            if c["phones"]:
                btns.append(("chat-message-new-symbolic", _("Message"), lambda: system.launch(msgs.desktop_id)))
                btns.append(("call-start-symbolic", _("Call"), lambda: system.launch(calls.desktop_id)))
            if c["mails"]:
                btns.append(("mail-send-symbolic", _("Write e-mail"),
                             lambda m=c["mails"][0]: system.launch(mail.desktop_id, ["mailto:" + m])))
            self._add(_("Contacts"), ResultRow("avatar-default-symbolic", c["name"], sub, buttons=btns,
                                               action=lambda: system.launch(cal.desktop_id)))
        for m in res["messages"]:
            self._add(_("Messages"), ResultRow("chat-message-new-symbolic", m["text"].replace("\n", " "), m["who"],
                                               system.when(m["time"]), lambda: system.launch(msgs.desktop_id)))
        for m in res["mail"]:
            self._add(_("Mail"), ResultRow("mail-unread-symbolic", m["subject"] or _("(no subject)"), m["from"],
                                           system.when(m["time"]), lambda: system.launch(mail.desktop_id)))
        for e in res["events"]:
            self._add(_("Calendar"), ResultRow("x-office-calendar-symbolic", e["title"],
                                               e["calendar"], system.event_when(e),
                                               lambda: system.launch(cal.desktop_id)))
        for s in res["music"]:
            self._add(_("Music"), ResultRow("folder-music-symbolic", s["title"], s["artist"], "",
                                            lambda: system.launch(music.desktop_id)))
        self._app_rows(q)
        if self.list.get_row_at_index(0) is None:
            row = ResultRow("system-search-symbolic", _("Nothing found for “%s”") % q)
            row.group = _("Results")
            row.set_activatable(False)
            self.list.append(row)
        self.list.select_row(self.list.get_row_at_index(0))
        return False

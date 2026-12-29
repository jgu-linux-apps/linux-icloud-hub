"""Application: tray hub, main window, search window, periodic refresh and update checks."""

import os
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, BUILD_DATE, VERSION, catalog, desktop, migrate, shortcut, style, system, widget  # noqa: E402,E501
from .aurora import AuroraTheme  # noqa: E402
from .config import Settings  # noqa: E402
from .i18n import _  # noqa: E402
from .tray import Tray  # noqa: E402

REFRESH_S = 60


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option("hidden", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Start hidden in the tray", None)
        self.add_main_option("search", ord("s"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Open the search window", None)
        self.add_main_option("panel", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Open the quick panel (what a click on the tray icon shows)", None)
        self.add_main_option("apps", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Open the Apps page", None)
        self._had_old_shortcut = migrate.run()
        self.settings = Settings()
        self.win = None
        self.search_win = None
        self.quick = None
        self.tray = None
        self.theme = None
        self.widget = None
        self._widget_listeners = {}
        self._widget_lid = 0
        self.glance = {}
        self._held = False
        self._last_update_check = 0
        self.last_check_text = ""

    # ------------------------------------------------------------ startup
    def do_startup(self):
        Adw.Application.do_startup(self)
        sm = Adw.StyleManager.get_default()
        self._follow_system_scheme()
        style.install_base()
        self.theme = AuroraTheme(extra=style.AURORA)
        self.theme.apply(self.settings.get("theme"))
        sm.connect("notify::dark", lambda *_: self._theme_changed())
        for name, cb, accels in (("preferences", self._prefs, ["<Primary>comma"]),
                                 ("about", self._about, []),
                                 ("search", lambda *_: self.show_search(), ["<Primary>k"]),
                                 ("show-apps", lambda *_: self.show_page("apps"), []),
                                 ("check-updates", lambda *_: self.check_updates(), ["<Primary>u"]),
                                 ("show", lambda *_: self.show_window(), []),
                                 ("quit", lambda *_: self.quit(), ["<Primary>q"])):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", cb)
            self.add_action(a)
            if accels:
                self.set_accels_for_action("app." + name, accels)
        self.widget = widget.WidgetSwitch(self._widget_changed)
        from .window import MainWindow
        self.win = MainWindow(self)
        self.tray = Tray(APP_ID, APP_NAME, desktop.tray_icon_name(sm.get_dark(), False),
                         self.toggle_quick, self._tray_items())
        if not self._held:
            self.hold()      # keep running in the tray without a window
            self._held = True
        desktop.ensure_icon_watcher()
        if self.settings.get("autostart"):
            desktop.set_autostart(True)
        if self._had_old_shortcut and self.settings.get("search_shortcut"):
            shortcut.set_enabled(True)      # moved from the old 0.1.x name
        self.win.apps.load_cached()
        self.refresh_all()
        GLib.timeout_add_seconds(REFRESH_S, self._tick)
        GLib.timeout_add_seconds(20, self._maybe_check_updates)

    def do_command_line(self, cmd):
        opts = cmd.get_options_dict().end().unpack()
        if opts.get("search"):
            self.show_search()
        elif opts.get("panel"):
            self.toggle_quick()
        elif opts.get("apps"):
            self.show_page("apps")
        elif not opts.get("hidden"):
            self.show_window()
        return 0

    def do_activate(self):
        self.show_window()

    # ------------------------------------------------------------ windows
    def show_window(self):
        self.win.present()
        self.refresh_all()

    def toggle_window(self):
        if self.win.get_visible() and self.win.is_active():
            self.win.set_visible(False)
        else:
            self.show_window()

    def toggle_quick(self):
        if self.quick is None:
            from .quickpanel import QuickPanel
            self.quick = QuickPanel(self)
        self.quick.toggle()

    def show_page(self, name, install=None):
        if install and install in {i.key for i in catalog.others()}:
            name = "other"
        self.win.stack.set_visible_child_name(name)
        if install:
            self.win.apps.install_key(install)
        self.show_window()

    def show_search(self):
        if self.search_win is None:
            from .spotlight import SearchWindow
            self.search_win = SearchWindow(self)
        self.search_win.open()

    def tray_available(self):
        return self.tray is not None and self.tray.bus is not None

    def toast(self, text):
        if self.win.get_visible():
            self.win.toasts.add_toast(Adw.Toast(title=text, timeout=5))
        else:   # e.g. "Check for updates" from the tray menu
            n = Gio.Notification.new(APP_NAME)
            n.set_body(text)
            n.set_default_action("app.show-apps")
            self.send_notification("status", n)

    # ------------------------------------------------------------ theme / prefs
    def set_theme(self, name):
        self.settings.set("theme", name)
        self.theme.apply(name)

    def set_mode(self, mode):
        """auto | light | dark: Aurora (or Adwaita) light or dark by hand, or like the system."""
        self.settings.set("mode", mode)
        self._apply_scheme()
        self.write_widget()

    def set_lang(self, lang):
        self.settings.set("lang", lang)

    def restart(self):
        """Start a new instance once this one has gone (the D-Bus name is free), then quit."""
        import shlex
        import sys
        cmd = " ".join(shlex.quote(a) for a in [sys.executable, "-m", "linux_icloud_hub"]) \
            if not os.path.exists("/usr/bin/linux-icloud-hub") else "/usr/bin/linux-icloud-hub"
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)
        GLib.spawn_async(["/bin/sh", "-c", "sleep 1.5; exec %s" % cmd], envp=[f"{k}={v}" for k, v in env.items()],
                         flags=GLib.SpawnFlags.DEFAULT)
        self.quit()

    def _theme_changed(self):
        self._update_tray()

    # ------------------------------------------------------------ desktop widget
    def write_widget(self):
        widget.write(self.glance, self.settings.get("mode"))

    def _widget_changed(self):
        self._update_tray()
        for cb in list(self._widget_listeners.values()):
            cb()

    def connect_widget_listener(self, cb):
        self._widget_lid += 1
        self._widget_listeners[self._widget_lid] = cb
        return self._widget_lid

    def disconnect_widget_listener(self, lid):
        self._widget_listeners.pop(lid, None)

    def toggle_widget(self):
        if self.widget.available:
            self.widget.set_enabled(not self.widget.enabled)
        else:
            self._prefs()

    def _follow_system_scheme(self):
        """Light/dark like the system: color-scheme first (libadwaita reads it through the portal);
        gtk-theme (e.g. Yaru-dark) only when color-scheme is left at 'default'."""
        sm = Adw.StyleManager.get_default()
        try:
            iface = Gio.Settings.new("org.gnome.desktop.interface")
        except Exception:
            mode = self.settings.get("mode")
            sm.set_color_scheme({"light": Adw.ColorScheme.FORCE_LIGHT, "dark": Adw.ColorScheme.FORCE_DARK}
                                .get(mode, Adw.ColorScheme.DEFAULT))
            self._apply_scheme = self._follow_system_scheme
            return

        def apply(*_a):
            mode = self.settings.get("mode")
            if mode in ("light", "dark"):       # chosen by hand in Preferences
                sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK if mode == "dark" else Adw.ColorScheme.FORCE_LIGHT)
                return
            scheme = iface.get_string("color-scheme") if "color-scheme" in iface.list_keys() else "default"
            if scheme == "default" and iface.get_string("gtk-theme").lower().endswith("-dark"):
                sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            else:
                sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
        self._iface_settings = iface
        self._apply_scheme = apply
        iface.connect("changed::color-scheme", apply)
        iface.connect("changed::gtk-theme", apply)
        apply()

    def set_autostart(self, on):
        desktop.set_autostart(on)

    def _prefs(self, *_a):
        from .window import preferences
        self.show_window()
        preferences(self, self.win)

    def _about(self, *_a):
        self.show_window()
        kw = dict(application_name=APP_NAME, application_icon=APP_ID, version=VERSION, developer_name="JGu",
                  website="https://github.com/jgu-linux-apps/linux-icloud-hub",
                  comments=_("One hub for the iCloud and Apple apps of the JGu Linux Apps series. "
                             "Supported by Claude.\nBuild %s") % BUILD_DATE,
                  license_type=Gtk.License.CUSTOM,
                  license=_("Free to use and to share unmodified. Not affiliated with Apple Inc."))
        if hasattr(Adw, "AboutDialog"):
            Adw.AboutDialog(**kw).present(self.win)
        else:
            Adw.AboutWindow(transient_for=self.win, **kw).present()

    # ------------------------------------------------------------ refresh
    def refresh_all(self, force=False):
        self.win.today.refresh()
        self.win.other.refresh()
        self.win.apps.refresh_accounts()
        if force:
            self.win.apps.check(force=True)

    def _tick(self):
        self.win.today.refresh()
        self.win.other.refresh()
        return True

    def _maybe_check_updates(self):
        if self.settings.get("check_updates"):
            interval = float(self.settings.get("check_interval_h") or 6) * 3600
            if time.time() - self._last_update_check >= interval:
                self._last_update_check = time.time()
                self.win.apps.check()
        return True

    def check_updates(self):
        self._last_update_check = time.time()
        self.win.apps.check(force=True, notify=True)

    def install_app(self, key):
        self.win.apps.install_now(key)

    def install_busy(self, key):
        r = self.win.apps.row(key)
        return bool(r and r.busy)

    def updates_count(self):
        return self.win.apps.updates_count() if self.win else 0

    def on_updates_checked(self):
        n = self.updates_count()
        self.win.set_updates_badge(n)
        self.win.today.update_button()
        self._update_tray()
        notified = dict(self.settings.get("notified_versions") or {})
        new = [(info, ver) for info, ver in self.win.apps.updates_list() if notified.get(info.package) != ver]
        if new:
            for info, ver in new:
                notified[info.package] = ver
            self.settings.set("notified_versions", notified)
            n = Gio.Notification.new(_("Updates available"))
            n.set_body(", ".join("%s %s" % (i.name.replace("Linux ", ""), v) for i, v in new))
            n.set_default_action("app.show-apps")
            n.add_button(_("Show"), "app.show-apps")
            self.send_notification("updates", n)

    def on_glance(self, d):
        self.glance = d
        self.write_widget()
        self._update_tray()
        if self.quick is not None and self.quick.get_visible():
            self.quick.fill(d)

    # ------------------------------------------------------------ tray
    def _tray_items(self):
        d = self.glance or {}
        A = catalog.by_key
        # GNOME's AppIndicator extension opens this menu on a single click and sends Activate only on a
        # double click, so the quick panel is also the first menu entry
        items = [(20, _("Quick panel (or double-click the icon)"), self.toggle_quick), (21, None, None)]
        mail, msg, calls = d.get("mail"), d.get("msg"), d.get("calls")

        def opener(key):
            info = A(key)
            return lambda: system.launch(info.desktop_id) if system.app_info(info.desktop_id) else \
                self.show_page("apps", install=key)
        items.append((1, _("Mail") + ("  (%d)" % mail["unread"] if mail and mail["unread"] else ""),
                      opener("mail")))
        items.append((2, _("Calendar"), opener("calendar")))
        items.append((3, _("Messages") + ("  (%d)" % msg["unread"] if msg and msg["unread"] else ""),
                      opener("messages")))
        items.append((4, _("Calls") + ("  (%d %s)" % (calls["missed"], _("missed"))
                                       if calls and calls["missed"] else ""), opener("calls")))
        items.append((5, _("Photos"), opener("photos")))
        items.append((6, "Apple Music", opener("music")))
        items.append((15, "iCloud Notes", opener("notes")))
        items.append((16, "iCloud Drive", opener("drive")))
        items.append((7, None, None))
        cal = d.get("cal")
        if cal and cal["events"]:
            e = cal["events"][0]
            items.append((8, "📅 %s – %s" % (system.event_when(e), e["title"]), opener("calendar")))
        items.append((9, _("Search… (Ctrl+Alt+Space)"), self.show_search))
        w = self.widget
        if w is not None and (w.available or w.installed):
            if w.available:
                items.append((14, _("Desktop widget"), self.toggle_widget,
                              {"toggle-type": "checkmark", "toggle-state": 1 if w.enabled else 0}))
            else:
                items.append((14, _("Desktop widget (after the next login)"), None, {"enabled": False}))
        n = self.updates_count()
        if n:
            items.append((10, _("Updates available: %d") % n, lambda: self.show_page("apps")))
        else:
            items.append((10, _("Check for updates"), self.check_updates))
        items.append((11, _("Open Hub"), self.show_window))
        items.append((12, None, None))
        items.append((13, _("Quit"), self.quit))
        return items

    def _update_tray(self):
        if self.tray is None:
            return
        d = self.glance or {}
        count = sum(((d.get("mail") or {}).get("unread") or 0, (d.get("msg") or {}).get("unread") or 0,
                     (d.get("calls") or {}).get("missed") or 0))
        attention = count > 0 or self.updates_count() > 0
        self.tray.set_icon(desktop.tray_icon_name(Adw.StyleManager.get_default().get_dark(), attention))
        tip = [APP_NAME]
        if count:
            tip.append(_("%d new") % count)
        if self.updates_count():
            tip.append(_("%d update(s)") % self.updates_count())
        self.tray.set_tooltip(" · ".join(tip))
        self.tray.set_items(self._tray_items())


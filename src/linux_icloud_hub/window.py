"""Main window (Today + Apps) and the preferences dialog."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

from . import APP_NAME, shortcut, widget  # noqa: E402
from .apps_page import AppsPage  # noqa: E402
from .other_page import OtherPage  # noqa: E402
from .i18n import _  # noqa: E402
from .today import TodayPage  # noqa: E402


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.app = app
        w, h = app.settings.get("window") or (1180, 760)
        self.set_default_size(max(900, int(w)), max(620, int(h)))
        self.toasts = Adw.ToastOverlay()
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.stack = Adw.ViewStack()
        sw = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(sw)
        search = Gtk.Button(icon_name="system-search-symbolic", tooltip_text=_("Search everything (Ctrl+K)"))
        search.connect("clicked", lambda *_: app.show_search())
        header.pack_start(search)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("Refresh"))
        refresh.connect("clicked", lambda *_: app.refresh_all(force=True))
        header.pack_start(refresh)
        menu = Gio.Menu()
        menu.append(_("Check for updates"), "app.check-updates")
        menu.append(_("Preferences"), "app.preferences")
        menu.append(_("About"), "app.about")
        menu.append(_("Quit"), "app.quit")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True))
        tv.add_top_bar(header)

        self.today = TodayPage(app)
        self.apps = AppsPage(app)
        self.p_today = self.stack.add_titled_with_icon(self.today, "today", _("Today"), "go-home-symbolic")
        self.p_apps = self.stack.add_titled_with_icon(self.apps, "apps", _("Apps"),
                                                      "system-software-install-symbolic")
        self.other = OtherPage(app, self.apps)
        self.p_other = self.stack.add_titled_with_icon(self.other, "other", _("Other"), "view-app-grid-symbolic")
        tv.set_content(self.stack)
        self.toasts.set_child(tv)
        self.set_content(self.toasts)
        self.connect("close-request", self._on_close)

    def set_updates_badge(self, n):
        self.p_apps.set_badge_number(n)
        self.p_apps.set_needs_attention(n > 0)

    def _on_close(self, *_a):
        w, h = self.get_default_size()
        self.app.settings.set("window", [w, h])
        if self.app.settings.get("close_to_tray") and self.app.tray_available():
            self.set_visible(False)
            return True
        self.app.quit()
        return False


def preferences(app, parent):
    s = app.settings
    page = Adw.PreferencesPage()
    look = Adw.PreferencesGroup(title=_("Appearance"))
    theme = Adw.ComboRow(title=_("Theme"), subtitle=_("Aurora or the plain GNOME look"),
                         model=Gtk.StringList.new(["Aurora", _("System")]))
    theme.set_selected(0 if s.get("theme") == "aurora" else 1)
    theme.connect("notify::selected", lambda r, *_: app.set_theme("aurora" if r.get_selected() == 0 else "system"))
    look.add(theme)
    modes = [("auto", _("Auto")), ("light", _("Light")), ("dark", _("Dark"))]
    mode = Adw.ActionRow(title=_("Mode"), subtitle=_("Light or dark, or like the system"))
    current = s.get("mode") if s.get("mode") in dict(modes) else "auto"
    if hasattr(Adw, "ToggleGroup"):          # libadwaita ≥ 1.7: a segmented switch
        tg = Adw.ToggleGroup(valign=Gtk.Align.CENTER)
        tg.add_css_class("round")
        for key, title in modes:
            tg.add(Adw.Toggle(name=key, label=title))
        tg.set_active_name(current)
        tg.connect("notify::active-name", lambda g, *_: app.set_mode(g.get_active_name() or "auto"))
        mode.add_suffix(tg)
    else:
        dd = Gtk.DropDown.new_from_strings([t for _k, t in modes])
        dd.set_valign(Gtk.Align.CENTER)
        dd.set_selected([k for k, _t in modes].index(current))
        dd.connect("notify::selected", lambda d, *_: app.set_mode(modes[d.get_selected()][0]))
        mode.add_suffix(dd)
    look.add(mode)
    page.add(look)

    lang = Adw.PreferencesGroup(title=_("Language"))
    langs = [("auto", _("Like the system")), ("pl", "Polski"), ("en", "English")]
    lrow = Adw.ComboRow(title=_("App language"), subtitle=_("Applied after a restart of the hub"),
                        model=Gtk.StringList.new([t for _k, t in langs]))
    keys = [k for k, _t in langs]
    lrow.set_selected(keys.index(s.get("lang")) if s.get("lang") in keys else 0)
    restart = Gtk.Button(label=_("Restart now"), valign=Gtk.Align.CENTER, visible=False)
    restart.add_css_class("suggested-action")
    restart.connect("clicked", lambda *_: app.restart())
    lrow.add_suffix(restart)
    from .i18n import LANG, SYSTEM_LANG

    def lang_changed(r, *_a):
        key = keys[r.get_selected()]
        app.set_lang(key)
        restart.set_visible((SYSTEM_LANG if key == "auto" else key) != LANG)
    lrow.connect("notify::selected", lang_changed)
    lang.add(lrow)
    page.add(lang)

    wg = Adw.PreferencesGroup(title=_("Desktop widget"))
    wrow = Adw.SwitchRow(title=_("Show the widget on the desktop"))
    w = app.widget

    def sync_widget():
        wrow._sync = True
        wrow.set_active(w.enabled)
        wrow._sync = False
        wrow.set_sensitive(w.available)
        wrow.set_subtitle(_("Under the windows; drag it to move, right-click for options") if w.available
                          else _("Available after you log out and back in (GNOME Shell loads it at login)")
                          if w.installed else _("Needs GNOME Shell"))
    wrow._sync = False
    wrow.connect("notify::active", lambda r, *_: None if r._sync else w.set_enabled(r.get_active()))
    sync_widget()
    hid = app.connect_widget_listener(sync_widget)
    wg.add(wrow)
    ws = widget.settings()
    ws_ids = []
    if ws is not None:                      # the same choices as in the widget's right-click menu
        def choice(title, subtitle, key, values, names):
            row = Adw.ComboRow(title=title, subtitle=subtitle, model=Gtk.StringList.new(names))

            def show(*_a):
                value = ws.get_string(key)
                row.set_selected(values.index(value) if value in values else 0)
            show()
            row.connect("notify::selected", lambda r, *_a: ws.get_string(key) == values[r.get_selected()]
                        or ws.set_string(key, values[r.get_selected()]))
            ws_ids.append(ws.connect("changed::" + key, show))
            wg.add(row)
        choice(_("View"), _("What the widget shows"), "view", widget.VIEWS,
               [_("Mail and Calendar"), _("Mail only"), _("Calendar only"), _("Today")])
        choice(_("Size"), "", "size", widget.SIZES, [_("Small"), _("Medium")])

    def closed(*_a):
        app.disconnect_widget_listener(hid)
        while ws_ids:
            ws.disconnect(ws_ids.pop())
    page.add(wg)

    beh = Adw.PreferencesGroup(title=_("Behaviour"))

    def switch(title, subtitle, key, cb=None):
        row = Adw.SwitchRow(title=title, subtitle=subtitle, active=bool(s.get(key)))

        def changed(r, *_a):
            s.set(key, r.get_active())
            if cb:
                cb(r.get_active())
        row.connect("notify::active", changed)
        beh.add(row)
        return row

    switch(_("Keep running in the tray"), _("Closing the window keeps the tray icon"), "close_to_tray")
    switch(_("Start at login"), _("Starts hidden in the tray"), "autostart", app.set_autostart)
    sc = switch(_("Search shortcut Ctrl+Alt+Space"),
                _("Adds a custom shortcut in GNOME Settings → Keyboard"), "search_shortcut", shortcut.set_enabled)
    sc.set_sensitive(shortcut.available())
    switch(_("Check for updates automatically"), _("Every 6 hours, on github.com/jgu-linux-apps"), "check_updates")
    page.add(beh)

    if hasattr(Adw, "PreferencesDialog"):
        dlg = Adw.PreferencesDialog()
        dlg.add(page)
        dlg.connect("closed", closed)
        dlg.present(parent)
    else:
        dlg = Adw.PreferencesWindow(transient_for=parent, modal=True)
        dlg.add(page)
        dlg.connect("close-request", lambda *_: closed() or False)
        dlg.present()
    return dlg

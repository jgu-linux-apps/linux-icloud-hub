"""Offscreen screenshots of the hub (run under dbus-run-session, see run_ui.sh).

Usage: python3 tests/shots.py OUT_DIR [light|dark] [today|apps|search]
One page per run (multi-page runs can hang the renderer).
"""
import os
import shutil
import subprocess
import sys

os.environ["GSETTINGS_BACKEND"] = "memory"    # never write the user's real settings

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, GLib, Graphene, Gtk  # noqa: E402

from linux_icloud_hub import config, desktop, migrate  # noqa: E402

OUT = sys.argv[1]
SCHEME = sys.argv[2] if len(sys.argv) > 2 else "light"
PAGE = sys.argv[3] if len(sys.argv) > 3 else "today"
os.makedirs(OUT, exist_ok=True)

# no side effects on the real desktop / settings
config.CONFIG_DIR = OUT
config.SETTINGS_FILE = os.path.join(OUT, "settings.json")
desktop.ensure_icon_watcher = lambda: None
desktop.set_autostart = lambda on: None
migrate.run = lambda: False
from linux_icloud_hub import widget as _widget  # noqa: E402
_widget.CACHE_DIR = OUT                    # the widget snapshot goes to OUT, not ~/.cache
_widget.SNAPSHOT = os.path.join(OUT, "widget.json")
_ext = os.path.join(OUT, "extensions", _widget.UUID)      # the widget from this source tree
shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "widget-extension"), _ext,
                dirs_exist_ok=True)
subprocess.run(["glib-compile-schemas", os.path.join(_ext, "schemas")], check=True)
_widget.EXTENSION_DIRS = (os.path.join(OUT, "extensions"),)

from linux_icloud_hub import app as appmod  # noqa: E402

appmod.App._maybe_check_updates = lambda self: True
from linux_icloud_hub import quickpanel, system  # noqa: E402
if os.environ.get("HUB_ONLY"):    # simulate a computer with only these apps installed, e.g. HUB_ONLY=mail
    from linux_icloud_hub import catalog
    _keep = {catalog.by_key(k).desktop_id for k in os.environ["HUB_ONLY"].split(",")}
    _real = system.app_info
    system.app_info = lambda d: _real(d) if d in _keep else None
quickpanel.QuickPanel._focus_changed = lambda self, *a: None    # the test window may not get focus


if os.environ.get("PHONE_UNPAIRED"):
    from linux_icloud_hub import system as _sys
    _sys.iphone_paired = lambda: None


if os.environ.get("DEMO"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import demo
    demo.install()


def snap(widget, name):
    w, h = widget.get_width(), widget.get_height()
    p = Gtk.WidgetPaintable.new(widget)
    s = Gtk.Snapshot()
    p.snapshot(s, w, h)
    node = s.to_node()
    path = os.path.join(OUT, "%s-%s-%s.png" % (PAGE, SCHEME, name))
    if node is None:
        print("SHOT empty", path, flush=True)
        return
    tex = widget.get_native().get_renderer().render_texture(node, Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(path)
    print("SHOT", path, w, h, flush=True)


def main():
    a = appmod.App()

    def go():
        if PAGE == "mode":         # Preferences → Mode by hand, no forced scheme
            a.set_mode(SCHEME)
            a.show_window()
            GLib.timeout_add(4000, lambda: (snap(a.win, "win"), a.quit()))
            return False
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if SCHEME == "dark" else Adw.ColorScheme.FORCE_LIGHT)
        if PAGE == "apps":
            a.show_page("apps")
            a.win.apps.check(force=True)
            GLib.timeout_add(9000, lambda: (snap(a.win, "win"), a.quit()))
        elif PAGE == "prefs":
            a.show_window()
            GLib.timeout_add(1500, lambda: (a._prefs(), False)[1])
            GLib.timeout_add(5000, lambda: (snap(a.win, "win"), a.quit()))
        elif PAGE == "menu":
            a.show_window()
            def pop():
                from gi.repository import Gtk as G
                w = a.win.get_content()
                stack = [w]
                while stack:
                    x = stack.pop()
                    if isinstance(x, G.MenuButton):
                        x.popup()
                    c = x.get_first_child()
                    while c is not None:
                        stack.append(c)
                        c = c.get_next_sibling()
                return False
            GLib.timeout_add(1500, pop)
            GLib.timeout_add(5000, lambda: (snap(a.win, "win"), a.quit()))
        elif PAGE == "phone":
            a.show_window()
            GLib.timeout_add(3000, lambda: (a.win.today.phone_btn.emit("clicked"), False)[1])
            GLib.timeout_add(5000, lambda: (snap(a.win, "win"), snap(a.win.today.phone_pop, "pop"), print("BTN", *[round(v) for v in (
                lambda b: (b.get_x(), b.get_y(), b.get_width(), b.get_height()))(
                a.win.today.phone_btn.compute_bounds(a.win)[1])], flush=True), a.quit()))
        elif PAGE == "other":
            a.show_page("other")
            a.win.apps.check(force=True)
            GLib.timeout_add(9000, lambda: (snap(a.win, "win"), a.quit()))
        elif PAGE == "panel":
            a.toggle_quick()
            GLib.timeout_add(5000, lambda: (snap(a.quick, "win"), a.quit()))
        elif PAGE == "search":
            a.show_search()
            a.search_win.entry.set_text(sys.argv[4] if len(sys.argv) > 4 else "an")
            GLib.timeout_add(5000, lambda: (snap(a.search_win, "win"), a.quit()))
        else:
            a.show_window()
            GLib.timeout_add(5000, lambda: (snap(a.win, "win"), a.quit()))
        return False
    a.connect("startup", lambda *_: GLib.timeout_add(800, go))
    GLib.timeout_add(40000, lambda: (print("TIMEOUT", flush=True), a.quit()))
    a.run(["x", "--hidden"])


main()

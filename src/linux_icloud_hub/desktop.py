"""Desktop integration: theme-dependent launcher icon, autostart, dock badge."""

import os
import re

from gi.repository import Gio, GLib

from . import APP_ID, BIN_NAME

HERE = os.path.dirname(os.path.abspath(__file__))
_DEV_ICONS = os.path.join(os.path.dirname(HERE), "data", "icons")
ICON_DIR = "/usr/share/%s/icons" % BIN_NAME if os.path.isdir("/usr/share/%s/icons" % BIN_NAME) else _DEV_ICONS
SYSTEM_DESKTOP = "/usr/share/applications/%s.desktop" % APP_ID
USER_APPS = os.path.join(GLib.get_user_data_dir(), "applications")
USER_DESKTOP = os.path.join(USER_APPS, "%s.desktop" % APP_ID)
AUTOSTART = os.path.join(GLib.get_user_config_dir(), "autostart", "%s.desktop" % APP_ID)
MARKER = "X-LinuxIcloudHub-Managed=theme-icon"


def app_icon_name(dark):
    return APP_ID + ("-dark" if dark else "")


def tray_icon_name(dark, unread):
    # The top bar can be light or dark (e.g. the Aurora theme follows the system style). On GNOME a
    # symbolic icon is painted by the Shell in the panel's text colour; the unread dot keeps the
    # theme's error colour. Other desktops get the colour design made for a dark panel.
    name = "linux-icloud-hub-panel" + ("-badge" if unread else "")
    return name + "-symbolic" if "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "") else name


def apply_launcher_icon(dark):
    """Make the dock / app grid icon follow the system theme.

    GNOME has no per-theme app icons, so we keep a user-level copy of the
    installed .desktop file whose Icon= points to the light or dark variant.
    GNOME Shell watches this folder and swaps the icon immediately.
    """
    if not os.path.exists(SYSTEM_DESKTOP):
        return
    try:
        if os.path.exists(USER_DESKTOP):
            with open(USER_DESKTOP, encoding="utf-8") as f:
                cur = f.read()
            if MARKER not in cur:
                return   # user's own override - leave it alone
        else:
            cur = ""
        with open(SYSTEM_DESKTOP, encoding="utf-8") as f:
            src = f.read()
        icon = app_icon_name(dark)
        out = re.sub(r"(?m)^Icon=.*$", "Icon=" + icon, src)
        if "TryExec=" not in out:
            out = out.replace("[Desktop Entry]\n", "[Desktop Entry]\nTryExec=/usr/bin/%s\n" % BIN_NAME, 1)
        out = out.replace("[Desktop Entry]\n", "[Desktop Entry]\n%s\n" % MARKER, 1)
        if out != cur:
            os.makedirs(USER_APPS, exist_ok=True)
            tmp = USER_DESKTOP + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(out)
            os.replace(tmp, USER_DESKTOP)
    except OSError:
        pass


ICON_WATCH = "/usr/share/%s/icon-watch.sh" % BIN_NAME
ICON_WATCH_AUTOSTART = os.path.join(GLib.get_user_config_dir(), "autostart", "%s-icon.desktop" % BIN_NAME)


def ensure_icon_watcher():
    """Dock / app grid icon that follows light/dark also while the hub is closed: a tiny helper script
    (started at login) copies the dark icon into ~/.local/share/icons in dark mode and removes it in light mode.
    Replaces the older per-run .desktop override."""
    # the 0.1.x/0.2.0 override (Icon=...-dark) would fight with the helper
    try:
        if os.path.exists(USER_DESKTOP):
            with open(USER_DESKTOP, encoding="utf-8") as f:
                if MARKER in f.read():
                    os.remove(USER_DESKTOP)
    except OSError:
        pass
    if not os.path.exists(ICON_WATCH):
        return
    try:
        os.makedirs(os.path.dirname(ICON_WATCH_AUTOSTART), exist_ok=True)
        text = ("[Desktop Entry]\nType=Application\nName=Linux iCloud Hub icon theme helper\n"
                "Comment=Keeps the app icon in step with the light/dark system theme\n"
                "Exec=%s\nNoDisplay=true\nX-GNOME-Autostart-enabled=true\n" % ICON_WATCH)
        cur = open(ICON_WATCH_AUTOSTART, encoding="utf-8").read() if os.path.exists(ICON_WATCH_AUTOSTART) else ""
        if cur != text:
            with open(ICON_WATCH_AUTOSTART, "w", encoding="utf-8") as f:
                f.write(text)
    except OSError:
        pass
    # the helper writes the dark icon only at login and on a theme change: after an update of the
    # package, replace an old copy of it right away
    copy = os.path.join(GLib.get_user_data_dir(), "icons", "hicolor", "scalable", "apps", APP_ID + ".svg")
    try:
        with open(os.path.join(ICON_DIR, APP_ID + "-dark.svg"), "rb") as f:
            dark = f.read()
        if os.path.exists(copy):
            with open(copy, "rb") as f:
                old = f.read()
            if old != dark:
                with open(copy, "wb") as f:
                    f.write(dark)
                os.utime(os.path.join(GLib.get_user_data_dir(), "icons", "hicolor"))   # icon theme re-read
    except OSError:
        pass
    # start it now when it is not running yet (first run after installing)
    try:
        import subprocess
        if subprocess.run(["pgrep", "-f", ICON_WATCH], capture_output=True).returncode != 0:
            subprocess.Popen(["/bin/sh", ICON_WATCH], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def set_autostart(enabled):
    try:
        if enabled:
            os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
            exe = "/usr/bin/%s" % BIN_NAME if os.path.exists("/usr/bin/%s" % BIN_NAME) else BIN_NAME
            with open(AUTOSTART, "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=Linux iCloud Hub\n"
                        "Exec=%s --hidden\nIcon=%s\nX-GNOME-Autostart-enabled=true\n"
                        "X-GNOME-Autostart-Delay=3\nNoDisplay=true\n" % (exe, APP_ID))
        elif os.path.exists(AUTOSTART):
            os.remove(AUTOSTART)
    except OSError:
        pass


class LauncherBadge:
    """Unread counter on the Ubuntu Dock icon (com.canonical.Unity.LauncherEntry)."""

    def __init__(self):
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            self.bus = None
        self.count = -1

    def set(self, count):
        if self.bus is None or count == self.count:
            return
        self.count = count
        try:
            self.bus.emit_signal(None, "/com/canonical/unity/launcherentry/%d" % abs(hash(APP_ID)),
                                 "com.canonical.Unity.LauncherEntry", "Update",
                                 GLib.Variant("(sa{sv})", ("application://%s.desktop" % APP_ID, {
                                     "count": GLib.Variant("x", count),
                                     "count-visible": GLib.Variant("b", count > 0)})))
        except GLib.Error:
            pass

"""One-time migration from the 0.1.x name "Linux iCloud All-in-One" (linux-icloud-all-in-one).

Moves the hub's own settings and cache to the new folders, removes the old autostart entry and the
old theme-icon launcher copy (both are re-created under the new name when needed), and moves the
optional Ctrl+Alt+Space shortcut to the new command. Only files the hub itself created are touched.
"""

import os
import shutil

from gi.repository import Gio, GLib

OLD_BIN = "linux-icloud-all-in-one"
OLD_ID = "io.github.jaro.LinuxIcloudAllInOne"
OLD_MARKER = "X-LinuxIcloudAllInOne-Managed"


def _move_dir(old, new):
    if os.path.isdir(old) and not os.path.exists(new):
        try:
            os.makedirs(os.path.dirname(new), exist_ok=True)
            shutil.move(old, new)
        except OSError:
            pass


def _remove_if(path, marker=None):
    try:
        if not os.path.isfile(path):
            return
        if marker:
            with open(path, encoding="utf-8") as f:
                if marker not in f.read():
                    return      # the user's own file - leave it alone
        os.remove(path)
    except OSError:
        pass


def _old_shortcut():
    """Remove the old custom shortcut; True when it was there."""
    from . import shortcut
    if not shortcut.available():
        return False
    s = Gio.Settings.new(shortcut.SCHEMA)
    old_path = shortcut.BASE + OLD_BIN + "/"
    paths = list(s.get_strv("custom-keybindings"))
    if old_path not in paths:
        return False
    paths.remove(old_path)
    s.set_strv("custom-keybindings", paths)
    item = Gio.Settings.new_with_path(shortcut.ITEM_SCHEMA, old_path)
    for k in ("name", "command", "binding"):
        item.reset(k)
    Gio.Settings.sync()
    return True


def run():
    """Returns True when the old search shortcut existed (the app then adds it under the new name)."""
    from . import config
    conf = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    _move_dir(os.path.join(conf, OLD_BIN), config.CONFIG_DIR)
    _move_dir(os.path.join(cache, OLD_BIN), config.CACHE_DIR)
    _remove_if(os.path.join(GLib.get_user_config_dir(), "autostart", OLD_ID + ".desktop"))
    _remove_if(os.path.join(GLib.get_user_data_dir(), "applications", OLD_ID + ".desktop"), OLD_MARKER)
    try:
        return _old_shortcut()
    except GLib.Error:
        return False

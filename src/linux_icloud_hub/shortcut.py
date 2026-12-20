"""Optional global search shortcut (Ctrl+Alt+Space) as a GNOME custom keyboard shortcut.

Wayland does not let apps grab global keys, so the shortcut is registered in GNOME Settings
(Keyboard -> Custom Shortcuts), where the user can see, change or remove it. It is only added
when the user turns the option on, and removed again when it is turned off.
"""

import shutil

from gi.repository import Gio

from . import APP_NAME, BIN_NAME

SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
ITEM_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
PATH = BASE + BIN_NAME + "/"
BINDING = "<Control><Alt>space"


def available():
    src = Gio.SettingsSchemaSource.get_default()
    return bool(src and src.lookup(SCHEMA, True) and src.lookup(ITEM_SCHEMA, True))


def enabled():
    if not available():
        return False
    return PATH in Gio.Settings.new(SCHEMA).get_strv("custom-keybindings")


def set_enabled(on):
    if not available():
        return False
    s = Gio.Settings.new(SCHEMA)
    paths = list(s.get_strv("custom-keybindings"))
    if on:
        exe = shutil.which(BIN_NAME) or BIN_NAME
        item = Gio.Settings.new_with_path(ITEM_SCHEMA, PATH)
        item.set_string("name", APP_NAME + " – Search")
        item.set_string("command", exe + " --search")
        item.set_string("binding", BINDING)
        if PATH not in paths:
            paths.append(PATH)
            s.set_strv("custom-keybindings", paths)
    else:
        if PATH in paths:
            paths.remove(PATH)
            s.set_strv("custom-keybindings", paths)
        item = Gio.Settings.new_with_path(ITEM_SCHEMA, PATH)
        for k in ("name", "command", "binding"):
            item.reset(k)
    Gio.Settings.sync()
    return True

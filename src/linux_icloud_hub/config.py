"""Settings (JSON) and XDG paths."""

import json
import os

from . import BIN_NAME

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), BIN_NAME)
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), BIN_NAME)
DOWNLOAD_DIR = os.path.join(CACHE_DIR, "downloads")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")

DEFAULTS = {
    "theme": "aurora",            # aurora | system
    "mode": "auto",               # auto (like the system) | light | dark
    "lang": "auto",               # auto (like the system) | pl | en; applied at start
    "close_to_tray": True,
    "autostart": False,
    "search_shortcut": False,     # Ctrl+Alt+Space as a GNOME custom shortcut (opt-in)
    "check_updates": True,
    "check_interval_h": 6,
    "notified_versions": {},      # package -> version we already notified about
    "window": [1180, 760],
}


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                self.data.update(saved)
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def save(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            tmp = SETTINGS_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, SETTINGS_FILE)
        except OSError:
            pass

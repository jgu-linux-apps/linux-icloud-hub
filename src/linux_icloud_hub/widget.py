"""The desktop widget: Mail + Calendar on the desktop, under the windows.

The widget is a GNOME Shell extension (linux-icloud-hub-widget@jgu, shipped in the .deb). It never reads
the mail database or the calendar itself: the hub writes ~/.cache/linux-icloud-hub/widget.json after each
refresh (the same data as the Mail and Calendar tiles on the Today page, already in the hub's language),
and the widget only shows that file, with its age when the hub is closed. The file is private (0600).

WidgetSwitch turns the extension on and off through GNOME Shell's own D-Bus service, like the Extensions
app does, so the choice survives a new login.
"""
import json
import logging
import os
import time

from gi.repository import Gio, GLib

from . import VERSION, catalog, system
from .config import CACHE_DIR
from .i18n import LANG, _

log = logging.getLogger(__name__)

UUID = "linux-icloud-hub-widget@jgu"
SNAPSHOT = os.path.join(CACHE_DIR, "widget.json")
FORMAT = 1
MAIL_ITEMS = 4
EVENTS = 300        # all events of the next days (the day strip needs them); only a safety limit
SCHEMA = "org.gnome.shell.extensions.linux-icloud-hub-widget"
VIEWS = ("both", "mail", "calendar", "today")
SIZES = ("small", "medium")
EXTENSION_DIRS = (os.path.expanduser("~/.local/share/gnome-shell/extensions"), "/usr/share/gnome-shell/extensions")

BUS_NAME = "org.gnome.Shell.Extensions"
PATH = "/org/gnome/Shell/Extensions"
IFACE = "org.gnome.Shell.Extensions"
TIMEOUT_MS = 5000
STATE_UNINSTALLED = 99


def _strings():
    days = [system.day_short(_monday_plus(i)) for i in range(7)]
    return {
        "mail": _("Mail"), "calendar": _("Calendar"), "unread": _("unread in Inbox"),
        "noevents": _("No events in the next 7 days"), "today": _("today"), "tomorrow": _("tomorrow"),
        "allday": _("all day"), "notitle": _("(no title)"), "days": days,
        "updated": _("Updated %s"), "ago": _("%s ago"), "min": _("%d min"), "h": _("%d h"), "d": _("%d d"),
        "open_mail": _("Open Mail"), "open_cal": _("Open Calendar"), "open_hub": _("Open Linux iCloud Hub"),
        "size": _("Size"), "small": _("Small"), "medium": _("Medium"), "hide": _("Hide widget"),
        "nomail": _("Open Mail once and sign in to see your inbox here."),
        "nocal": _("Open Calendar once and sign in to see your events here."),
        "days_long": system.day_names(), "months": system.month_names(),
        "upcoming": _("Upcoming"), "of": _("%d of %d"), "noday": _("No events on this day"),
        "notoday": _("No more events today"), "unread_n": _("Unread: %d"), "nounread": _("No unread mail"),
        "view": _("View"), "both": _("Mail and Calendar"), "only_mail": _("Mail only"),
        "only_cal": _("Calendar only"), "view_today": _("Today"),
        "noapp": _("Not installed – install it from Linux iCloud Hub."),
        "nodata": _("Start Linux iCloud Hub to see your mail and calendar here"),
    }


def _monday_plus(i):
    from datetime import date, timedelta
    d = date(2024, 1, 1)          # a Monday
    return d + timedelta(days=i)


def snapshot(glance, mode):
    """The widget's data from the Today page's glance dict."""
    mail_info, cal_info = catalog.by_key("mail"), catalog.by_key("calendar")
    out = {"format": FORMAT, "version": VERSION, "lang": LANG, "mode": mode, "fetched": int(time.time()),
           "apps": {"mail": mail_info.desktop_id, "calendar": cal_info.desktop_id,
                    "hub": "io.github.jaro.LinuxIcloudHub.desktop"},
           "strings": _strings()}

    m = glance.get("mail")
    if not system.app_info(mail_info.desktop_id):
        out["mail"] = {"state": "noapp"}
    elif m is None:
        out["mail"] = {"state": "nodata"}
    else:
        out["mail"] = {"state": "ok", "unread": int(m.get("unread") or 0),
                       "items": [{"uid": int(it.get("uid") or 0), "from": it.get("from") or "", "subject": it.get("subject") or "",
                                  "when": system.when(it.get("time"))}
                                 for it in m.get("items", [])[:MAIL_ITEMS]]}

    c = glance.get("cal")
    if not system.app_info(cal_info.desktop_id):
        out["cal"] = {"state": "noapp"}
    elif c is None:
        out["cal"] = {"state": "nodata"}
    else:
        out["cal"] = {"state": "ok",
                      "events": [{"title": e.get("title") or "", "start": int(e["start"]), "end": int(e["end"]),
                                  "allday": bool(e.get("allday")), "color": e.get("color") or ""}
                                 for e in c.get("events", [])[:EVENTS]]}
    return out


def write(glance, mode):
    try:
        data = snapshot(glance or {}, mode)
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = SNAPSHOT + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, SNAPSHOT)
    except Exception as e:  # noqa: BLE001 - the widget is optional; never break the hub
        log.warning("widget snapshot: %s", e)


def installed():
    return any(os.path.isfile(os.path.join(base, UUID, "metadata.json")) for base in EXTENSION_DIRS)


def settings():
    """The widget's own GSettings (view, size), shared with its right-click menu; None when not available.
    The schema is in the extension's folder, not in the system-wide ones."""
    for base in EXTENSION_DIRS:
        path = os.path.join(base, UUID, "schemas")
        if not os.path.isfile(os.path.join(path, "gschemas.compiled")):
            continue
        try:
            source = Gio.SettingsSchemaSource.new_from_directory(path, Gio.SettingsSchemaSource.get_default(), False)
        except GLib.Error as e:
            log.warning("widget settings: %s", e.message)
            continue
        schema = source.lookup(SCHEMA, False)
        # an older copy of the extension has no view: a missing key would abort the program
        return Gio.Settings.new_full(schema, None, None) if schema and schema.has_key("view") else None
    return None


def _is_on(info):
    if not info:
        return False
    if "enabled" in info:
        return bool(info["enabled"])
    return int(info.get("state", 0)) in (1, 8)       # ENABLED, ENABLING


class WidgetSwitch:
    """Knows whether GNOME Shell has the widget loaded (`available`) and on (`enabled`)."""

    def __init__(self, on_change):
        self.on_change = on_change
        self.available = False
        self.enabled = False
        self.installed = installed()
        self.conn = None
        self._sub = 0
        try:
            self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._sub = self.conn.signal_subscribe(BUS_NAME, IFACE, "ExtensionStateChanged", PATH, None,
                                                   Gio.DBusSignalFlags.NONE, self._on_signal)
        except GLib.Error as e:
            log.info("widget switch unavailable: %s", e.message)
            self.conn = None
            return
        self.refresh()

    def _call(self, method, uuid, done):
        def finish(conn, res):
            try:
                done(conn.call_finish(res).unpack())
            except GLib.Error as e:       # no GNOME Shell, or it refused
                log.debug("%s failed: %s", method, e.message)
                done(None)
        self.conn.call(BUS_NAME, PATH, IFACE, method, GLib.Variant("(s)", (uuid,)), None,
                       Gio.DBusCallFlags.NONE, TIMEOUT_MS, None, finish)

    def refresh(self):
        if self.conn is not None:
            self._call("GetExtensionInfo", UUID, self._on_info)

    def _on_info(self, result):
        info = result[0] if result else {}
        self._apply(bool(info), _is_on(info))

    def _on_signal(self, conn, sender, path, iface, signal, params):
        uuid, info = params.unpack()
        if uuid == UUID:
            self._apply(bool(info) and int(info.get("state", 0)) != STATE_UNINSTALLED, _is_on(info))

    def _apply(self, available, enabled):
        self.installed = installed()
        if (available, enabled) != (self.available, self.enabled):
            self.available, self.enabled = available, enabled
            self.on_change()

    def set_enabled(self, on):
        if self.conn is None or not self.available:
            return
        self._call("EnableExtension" if on else "DisableExtension", UUID, lambda _r: self.refresh())

    def close(self):
        if self.conn is not None and self._sub:
            self.conn.signal_unsubscribe(self._sub)
        self._sub = 0

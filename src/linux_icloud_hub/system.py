"""Small system helpers: launching apps, Apple Music over MPRIS, iPhone over BlueZ, time formatting."""

import time
from datetime import datetime

from gi.repository import Gdk, Gio, GLib

from .i18n import LANG, _

MPRIS_NAME = "org.mpris.MediaPlayer2.linux_apple_music_player"
MPRIS_PATH = "/org/mpris/MediaPlayer2"


def app_info(desktop_id):
    if not desktop_id:
        return None
    try:
        return Gio.DesktopAppInfo.new(desktop_id)
    except TypeError:
        return None


def launch(desktop_id, uris=None):
    """Launch with a GDK launch context, so the app gets an XDG activation token and GNOME lets its
    window come to the front (without it Wayland only shows an "is ready" notification)."""
    info = app_info(desktop_id)
    if info is None:
        return False
    ctx = None
    display = Gdk.Display.get_default()
    if display is not None:
        ctx = display.get_app_launch_context()
        ctx.set_timestamp(Gdk.CURRENT_TIME)
    try:
        if uris:
            return info.launch_uris(uris, ctx)
        return info.launch([], ctx)
    except GLib.Error:
        return False


# ------------------------------------------------------------------ Apple Music (MPRIS)
class Music:
    def __init__(self, on_change):
        self.on_change = on_change
        self.proxy = None
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            self.bus = None
            return
        Gio.bus_watch_name_on_connection(self.bus, MPRIS_NAME, Gio.BusNameWatcherFlags.NONE,
                                         self._appeared, self._vanished)

    def _appeared(self, conn, name, owner):
        Gio.DBusProxy.new(conn, Gio.DBusProxyFlags.NONE, None, MPRIS_NAME, MPRIS_PATH,
                          "org.mpris.MediaPlayer2.Player", None, self._proxy_ready)

    def _proxy_ready(self, src, res):
        try:
            self.proxy = Gio.DBusProxy.new_finish(res)
        except GLib.Error:
            self.proxy = None
            return
        self.proxy.connect("g-properties-changed", lambda *_: self.on_change())
        self.on_change()

    def _vanished(self, conn, name):
        self.proxy = None
        self.on_change()

    def state(self):
        """{title, artist, playing} or None when the player is not running."""
        if self.proxy is None:
            return None
        md = self.proxy.get_cached_property("Metadata")
        st = self.proxy.get_cached_property("PlaybackStatus")
        md = md.unpack() if md is not None else {}
        artist = md.get("xesam:artist") or []
        if isinstance(artist, str):
            artist = [artist]
        return {"title": md.get("xesam:title") or "", "artist": ", ".join(artist),
                "playing": (st.unpack() if st is not None else "") == "Playing"}

    def call(self, method):
        if self.proxy is not None:
            self.proxy.call(method, None, Gio.DBusCallFlags.NONE, -1, None, None, None)


# ------------------------------------------------------------------ iPhone over Bluetooth
def iphone_connected():
    """Name of a connected Apple phone (BlueZ), or None."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res = bus.call_sync("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
                            None, GLib.VariantType("(a{oa{sa{sv}}})"), Gio.DBusCallFlags.NONE, 2000, None)
    except GLib.Error:
        return None
    for _path, ifaces in res.unpack()[0].items():
        dev = ifaces.get("org.bluez.Device1")
        if not dev or not dev.get("Connected"):
            continue
        name = dev.get("Alias") or dev.get("Name") or ""
        if "iphone" in name.lower() or (dev.get("Icon") == "phone"):
            return name
    return None


def iphone_paired():
    """(object path, name) of a paired but not connected Apple phone (BlueZ), or None."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res = bus.call_sync("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
                            None, GLib.VariantType("(a{oa{sa{sv}}})"), Gio.DBusCallFlags.NONE, 2000, None)
    except GLib.Error:
        return None
    for path, ifaces in res.unpack()[0].items():
        dev = ifaces.get("org.bluez.Device1")
        if not dev or not dev.get("Paired"):
            continue
        name = dev.get("Alias") or dev.get("Name") or ""
        if "iphone" in name.lower() or dev.get("Icon") == "phone":
            return path, name
    return None


def bluetooth_powered():
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res = bus.call_sync("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
                            None, GLib.VariantType("(a{oa{sa{sv}}})"), Gio.DBusCallFlags.NONE, 2000, None)
    except GLib.Error:
        return None
    for _p, ifaces in res.unpack()[0].items():
        ad = ifaces.get("org.bluez.Adapter1")
        if ad is not None:
            return bool(ad.get("Powered"))
    return None


def iphone_connect(path, done):
    """Ask BlueZ to connect a paired phone; done(ok, message) runs in the main loop."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    except GLib.Error as e:
        done(False, e.message)
        return

    def fin(b, res):
        try:
            b.call_finish(res)
            done(True, "")
        except GLib.Error as e:
            done(False, e.message.split(":")[-1].strip())
    bus.call("org.bluez", path, "org.bluez.Device1", "Connect", None, None, Gio.DBusCallFlags.NONE,
             30000, None, fin)


def open_bluetooth_settings():
    import subprocess
    for cmd in (["gnome-control-center", "bluetooth"], ["blueman-manager"]):
        try:
            subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False


# ------------------------------------------------------------------ time formatting
_PL_DAYS = ["pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz."]
_EN_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_EN_DAYS_LONG = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
_PL_DAYS_LONG = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]
_PL_MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
              "października", "listopada", "grudnia"]


def day_short(d):
    return (_PL_DAYS if LANG == "pl" else _EN_DAYS)[d.weekday()]


def day_names():
    """Full weekday names, Monday first, in the hub's language (for the desktop widget)."""
    return list(_PL_DAYS_LONG if LANG == "pl" else _EN_DAYS_LONG)


def month_names():
    """Month names as used in long_date()."""
    return list(_PL_MONTHS if LANG == "pl" else _EN_MONTHS)


def long_date(d):
    if LANG == "pl":
        return "%s, %d %s" % (_PL_DAYS_LONG[d.weekday()], d.day, _PL_MONTHS[d.month - 1])
    # own names: GTK sets the C library locale to the system's, which may differ from the chosen language
    return "%s, %s %d" % (_EN_DAYS_LONG[d.weekday()], _EN_MONTHS[d.month - 1], d.day)


def when(ts):
    """Compact time: 09:41 today, 'yesterday', weekday within a week, else a date."""
    if not ts:
        return ""
    d = datetime.fromtimestamp(ts)
    now = datetime.now()
    days = (now.date() - d.date()).days
    if days == 0:
        return d.strftime("%H:%M")
    if days == 1:
        return _("yesterday")
    if 1 < days < 7:
        return day_short(d)
    return d.strftime("%d.%m") if LANG == "pl" else "%s %d" % (_EN_MONTHS[d.month - 1][:3], d.day)


def event_when(e):
    s = datetime.fromtimestamp(e["start"])
    today = datetime.now().date()
    days = (s.date() - today).days
    if days <= 0:
        dlabel = _("today")
    elif days == 1:
        dlabel = _("tomorrow")
    else:
        dlabel = day_short(s)
    if e["allday"]:
        return "%s · %s" % (dlabel, _("all day"))
    return "%s %s" % (dlabel, s.strftime("%H:%M"))


def greeting():
    h = time.localtime().tm_hour
    if h < 5 or h >= 18:
        return _("Good evening")
    if h < 12:
        return _("Good morning")
    return _("Good afternoon")

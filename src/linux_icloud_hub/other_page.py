"""The "Other" page: more apps of the JGu Linux Apps series, with the current weather on top."""

import os
import threading
import time
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from . import GITHUB_ORG, catalog, sources, system  # noqa: E402
from .apps_page import AppRow  # noqa: E402
from .i18n import LANG, _  # noqa: E402
from .today import clear, label  # noqa: E402

ORG_URL = "https://github.com/%s" % GITHUB_ORG


def _weather_icon(d, name, size):
    """Picture of a Weather Near You icon (its own SVG set), or a symbolic fallback."""
    folder = d.get("iconDir") or ""
    path = os.path.join(folder, "%s.svg" % name) if name and "/" not in name else ""
    if path and os.path.isfile(path):
        try:
            img = Gtk.Image.new_from_paintable(Gdk.Texture.new_from_filename(path))
            img.set_pixel_size(size)
            return img
        except GLib.Error:
            pass
    return Gtk.Image(icon_name="weather-few-clouds-symbolic", pixel_size=size)


class OtherPage(Gtk.ScrolledWindow):
    def __init__(self, app, apps_page):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.app = app
        clamp = Adw.Clamp(maximum_size=1040)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=22, margin_bottom=24,
                        margin_start=24, margin_end=24)
        clamp.set_child(outer)
        self.set_child(clamp)

        outer.append(label(_("More from JGu Linux Apps"), ("title-2",)))

        # weather card
        self.weather = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.weather.add_css_class("aio-tile")
        self.weather.set_cursor(Gdk.Cursor.new_from_name("pointer"))
        click = Gtk.GestureClick()
        click.connect("released", lambda *_: self._open("weather"))
        self.weather.add_controller(click)
        outer.append(self.weather)

        group = Adw.PreferencesGroup(title=_("Apps"),
                                     description=_("Installed from the latest release on "
                                                   "github.com/jgu-linux-apps. You type the administrator "
                                                   "password in the system dialog."))
        for info in catalog.others():
            r = AppRow(apps_page, info)
            group.add(r)
            apps_page.rows.append(r)      # checked and updated together with the iCloud apps
        outer.append(group)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info.add_css_class("aio-card")
        info.append(label(_("About the series"), ("aio-tile-title",)))
        info.append(label(_("JGu Linux Apps is a series of free apps for Ubuntu with GNOME: native, light, in Polish "
                            "and English, with the Aurora theme in light and dark mode. Supported by Claude."),
                          ("aio-dim",), wrap=True, lines=4, ellipsize=False))
        row = Gtk.Box(spacing=6)
        row.append(label(_("For more apps go to"), ("aio-dim",), ellipsize=False))
        row.append(Gtk.LinkButton(uri=ORG_URL, label="github.com/%s" % GITHUB_ORG))
        info.append(row)
        outer.append(info)

    def _open(self, key):
        i = catalog.by_key(key)
        if i and system.app_info(i.desktop_id):
            system.launch(i.desktop_id)
        else:
            r = self.app.win.apps.row(key)
            if r:
                r.set_expanded(True)

    # ------------------------------------------------------------ weather
    def refresh(self):
        threading.Thread(target=lambda: GLib.idle_add(self._render_weather, sources.weather_summary()),
                         daemon=True).start()

    def _render_weather(self, d):
        box = self.weather
        clear(box)
        info = catalog.by_key("weather")
        installed = system.app_info(info.desktop_id) is not None
        head = Gtk.Box(spacing=9)
        icon = Gtk.Image(pixel_size=22)
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        icon.set_from_icon_name(info.icon if installed and theme.has_icon(info.icon) else info.fallback_icon)
        head.append(icon)
        head.append(label(_("Weather"), ("aio-tile-title",)))
        box.append(head)
        if not installed:
            box.append(label(_("Weather Near You is not installed. Install it below to see the weather here."),
                             ("aio-dim",), wrap=True, lines=2))
            return False
        if not d:
            box.append(label(_("Open Weather Near You once to see the weather here."), ("aio-dim",)))
            return False
        cur, units = d["current"], d.get("units") or {}
        main = Gtk.Box(spacing=18)
        main.append(_weather_icon(d, cur.get("icon"), 72))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        t = Gtk.Label(xalign=0)
        t.add_css_class("aio-big")
        t.set_text("%s%s" % (_fmt(cur.get("temp")), units.get("temp", "°")))
        col.append(t)
        col.append(label(_condition(d, cur), ()))
        col.append(label(_("%s · feels like %s%s · ↑%s° ↓%s° · wind %s %s %s") % (
            d.get("place") or "", _fmt(cur.get("feels")), units.get("temp", "°"), _fmt(cur.get("hi")),
            _fmt(cur.get("lo")), cur.get("windDir") or "", cur.get("wind") or "", units.get("wind", "")),
            ("aio-dim", "aio-small")))
        main.append(col)
        days = Gtk.Box(spacing=8, hexpand=True, halign=Gtk.Align.END, homogeneous=True)
        for day in (d.get("days") or [])[:6]:
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            c.add_css_class("aio-day")
            c.append(label(_day_short(d, day), ("aio-dim", "aio-small"), xalign=0.5))
            c.append(_weather_icon(d, day.get("icon"), 30))
            c.append(label("%s° / %s°" % (_fmt(day.get("hi")), _fmt(day.get("lo"))), ("aio-small",), xalign=0.5,
                           ellipsize=False))
            days.append(c)
        main.append(days)
        box.append(main)
        age = time.time() - (d.get("fetched") or 0)
        when = datetime.fromtimestamp(d.get("fetched") or 0).strftime("%H:%M") if d.get("fetched") else "?"
        box.append(label(_("Updated at %s · %s · %s") % (when, d.get("provider") or "Open-Meteo",
                                                         _("data may be old") if age > 3 * 3600 else
                                                         _("click to open Weather Near You")),
                         ("aio-dim", "aio-small")))
        return False


# Weather Near You writes texts in its own language; the hub shows them in the hub's language
_CONDITIONS = {
    "sun": "Clear", "moon": "Clear", "partly-day": "Partly cloudy", "partly-night": "Partly cloudy",
    "clouds": "Cloudy", "fog": "Fog", "drizzle": "Drizzle", "rain": "Rain", "sleet": "Sleet", "snow": "Snow",
    "storm": "Thunderstorm",
}


def _condition(d, cur):
    if d.get("lang") == LANG and cur.get("condition"):
        return cur["condition"]
    key = _CONDITIONS.get(cur.get("icon") or "")
    return _(key) if key else (cur.get("condition") or "")


def _day_short(d, day):
    if d.get("lang") == LANG and day.get("dayShort"):
        return day["dayShort"]
    try:
        dt = datetime.strptime(day.get("date") or "", "%Y-%m-%d")
    except ValueError:
        return day.get("dayShort") or ""
    return system.day_short(dt)


def _fmt(v):
    if isinstance(v, (int, float)):
        return str(round(v))
    return str(v) if v is not None else "–"

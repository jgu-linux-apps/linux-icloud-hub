"""Demo data for promo screenshots: no real mail, contacts, messages or photos of the user.
Imported by tests/shots.py when DEMO=1."""

import math
import os
import random
import time

from linux_icloud_hub import sources, system

NOW = time.time()
DAY = 86400
DIR = os.environ.get("DEMO_DIR", "/tmp/hub-demo")


def _t(days, hour=None):
    t = time.localtime(NOW + days * DAY)
    if hour is None:
        return time.mktime(t)
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, hour, 0, 0, 0, 0, -1))


def _photos():
    """Abstract sunset / aurora / sea pictures drawn with PIL."""
    from PIL import Image, ImageDraw, ImageFilter
    os.makedirs(DIR, exist_ok=True)
    out = []
    palettes = [((255, 158, 94), (255, 94, 140), (66, 40, 120)), ((34, 211, 238), (124, 92, 255), (16, 20, 60)),
                ((134, 239, 172), (34, 197, 94), (15, 60, 50)), ((253, 224, 71), (251, 146, 60), (120, 40, 60)),
                ((147, 197, 253), (59, 130, 246), (20, 30, 80)), ((244, 114, 182), (168, 85, 247), (30, 20, 70)),
                ((254, 215, 170), (217, 119, 6), (60, 30, 20)), ((165, 243, 252), (14, 165, 233), (8, 47, 73))]
    rnd = random.Random(7)
    for i, (a, b, c) in enumerate(palettes):
        p = os.path.join(DIR, "p%d.png" % i)
        if not os.path.exists(p):
            W = H = 256
            im = Image.new("RGB", (W, H))
            d = ImageDraw.Draw(im)
            for y in range(H):
                f = y / H
                col = tuple(int(a[k] * (1 - f) + b[k] * f) if f < .6 else int(b[k] * (1 - (f - .6) / .4) + c[k] * (f - .6) / .4)
                            for k in range(3))
                d.line([(0, y), (W, y)], fill=col)
            d.ellipse([W * .55, H * .2, W * .8, H * .45], fill=tuple(min(255, v + 60) for v in a))
            pts = [(0, H)] + [(x, H * .68 + 22 * math.sin(x / 23 + i) + rnd.randint(-6, 6)) for x in range(0, W + 8, 8)] + [(W, H)]
            d.polygon(pts, fill=c)
            im.filter(ImageFilter.GaussianBlur(1.2)).save(p)
        out.append(p)
    return out


def install():
    mail = {"unread": 3, "items": [
        {"uid": 11, "from": "Apple", "subject": "Your iCloud storage plan has been renewed", "time": _t(0, 9)},
        {"uid": 12, "from": "Emma Lee", "subject": "Photos from the weekend trip", "time": _t(0, 8)},
        {"uid": 13, "from": "Northwind Air", "subject": "Your boarding pass for Friday", "time": _t(-1, 18)},
        {"uid": 14, "from": "GitHub", "subject": "New release: linux-icloud-mail 0.3.4", "time": _t(-2, 12)}]}
    events = [
        {"title": "Team stand-up", "start": _t(0, 10), "end": _t(0, 10) + 1800, "allday": False, "color": "#0088FF"},
        {"title": "Lunch with Emma", "start": _t(1, 13), "end": _t(1, 14), "allday": False, "color": "#FF2D55"},
        {"title": "Project review", "start": _t(2, 9), "end": _t(2, 10), "allday": False, "color": "#0088FF"},
        {"title": "Spanish lesson", "start": _t(2, 12), "end": _t(2, 13), "allday": False, "color": "#AF52DE"},
        {"title": "Dentist", "start": _t(2, 16), "end": _t(2, 17), "allday": False, "color": "#34C759"},
        {"title": "Dinner with Lucas", "start": _t(2, 19), "end": _t(2, 21), "allday": False, "color": "#FF2D55"},
        {"title": "Christmas Eve", "start": _t(4, 0), "end": _t(5, 0), "allday": True, "color": "#FF9500"},
        {"title": "Flight to Lisbon", "start": _t(5, 7), "end": _t(5, 10), "allday": False, "color": "#AF52DE"}]
    for e in events:
        e.setdefault("calendar", "Home")
        e.setdefault("location", "")
    msgs = {"unread": 2, "items": [
        {"who": "Emma Lee", "text": "See you at 1 at the usual place? 🍜", "time": _t(0, 9), "outgoing": False, "read": False},
        {"who": "Mom", "text": "Call me when you land ❤️", "time": _t(0, 7), "outgoing": False, "read": False},
        {"who": "Lucas", "text": "The tickets are booked!", "time": _t(-1, 20), "outgoing": False, "read": True},
        {"who": "Sophia", "text": "Thanks for the photos", "time": _t(-2, 15), "outgoing": True, "read": True}]}
    calls = {"missed": 1, "items": [
        {"who": "Mom", "number": "+1 555 0101", "type": "missed", "time": _t(0, 8)},
        {"who": "Lucas", "number": "+1 555 0142", "type": "received", "time": _t(-1, 19)},
        {"who": "Dr. Rivera", "number": "+1 555 0199", "type": "dialed", "time": _t(-2, 11)}]}
    thumbs = _photos()
    people = [{"name": "Emma Lee", "phones": ["+1 555 0123"], "mails": ["emma@example.com"]},
              {"name": "Emily Carter", "phones": ["+1 555 0177"], "mails": []}]

    sources.mail_summary = lambda limit=4: mail
    sources.calendar_summary = lambda days=8: {"events": events, "todos": []}
    sources.messages_summary = lambda limit=4: msgs
    sources.calls_summary = lambda limit=3, missed_days=2: calls
    sources.photos_summary = lambda limit=8: {"thumbs": thumbs[:limit]}
    sources.music_last_played = lambda: {"title": "Midnight City", "artist": "M83", "album": "Hurry Up, We're Dreaming"}
    sources.mail_account = lambda: "alex@icloud.com"
    sources.display_name = lambda: "Alex Morgan"
    sources.photos_signed_in = lambda: True
    sources.contacts_search = lambda q, limit=5: [p for p in people if q.lower() in p["name"].lower()][:limit]
    sources.mail_search = lambda q, limit=5: [dict(m, addr="emma@example.com", folder="INBOX")
                                              for m in mail["items"] if q.lower() in (m["from"] + m["subject"]).lower()]
    sources.messages_search = lambda q, limit=5: [m for m in msgs["items"] if q.lower() in (m["who"] + m["text"]).lower()]
    sources.calendar_search = lambda q, limit=5: [e for e in events if q.lower() in e["title"].lower()]
    sources.music_search = lambda q, limit=4: []
    real_weather = sources.weather_summary

    def weather():
        d = real_weather()
        if d:
            d = dict(d, place="Lisbon")
        return d
    sources.weather_summary = weather
    system.iphone_connected = lambda: "iPhone 16 Pro"
    import json
    os.makedirs(DIR, exist_ok=True)
    cal = os.path.join(DIR, "cal.json")
    with open(cal, "w") as f:
        json.dump({"user": "alex@icloud.com"}, f)
    sources.CAL_CACHE = cal

    # Linux iCloud Notes keeps no local data the hub could preview (only WebKit's cache and cookies; the
    # notes stay in iCloud), so there is no demo content for its tile. NOTES=absent shows the tile of a
    # computer without the app (Install button); otherwise it follows the real installation.
    if os.environ.get("NOTES") == "absent":
        from linux_icloud_hub import catalog
        notes_id = catalog.by_key("notes").desktop_id
        real_app_info = system.app_info
        system.app_info = lambda d: None if d == notes_id else real_app_info(d)
        from linux_icloud_hub import updates
        real_installed = updates.installed_version
        updates.installed_version = lambda p: None if p == "linux-icloud-notes" else real_installed(p)

    # Linux iCloud Notes has no GitHub release yet (the API answers 404): the same without going online,
    # so the "No release yet" state is shown even when GitHub's anonymous rate limit is used up
    from linux_icloud_hub import updates as _upd
    real_fetch = _upd.fetch_latest
    _upd.fetch_latest = lambda p, timeout=15: None if p == "linux-icloud-notes" else real_fetch(p, timeout)

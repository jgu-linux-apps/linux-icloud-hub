"""Read-only glance data from the other apps of the family.

The hub never signs in anywhere: it reads what the apps already keep on disk (SQLite databases opened
read-only, JSON caches) and talks to Apple Music over its MPRIS D-Bus interface. Every reader returns
None when its app is missing or has no data yet, and never raises.
"""

import glob
import json
import os
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta

HOME = os.path.expanduser("~")
CACHE = os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")

MAIL_DB_GLOB = os.path.join(CACHE, "linux-icloud-mail", "mail-*.db")
MAIL_SETTINGS = os.path.join(CONF, "linux-icloud-mail", "settings.json")
CAL_CACHE = os.path.join(CACHE, "linux-icloud-calendar", "cache.json")
MSG_DB = os.path.join(DATA, "linux-imessage", "messages.db")
CALLS_RECENTS = os.path.join(DATA, "linux-iphone-call-app", "recents.json")
CALLS_CONTACTS = os.path.join(DATA, "linux-iphone-call-app", "contacts.json")
MUSIC_HISTORY = os.path.join(DATA, "linux-apple-music-player", "history.jsonl")
PHOTOS_THUMBS = os.path.join(CACHE, "linux-icloud-photos", "thumbs")
PHOTOS_SESSION = os.path.join(CONF, "linux-icloud-photos", "session")


def _ro(path):
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=2)


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _digits(s):
    d = re.sub(r"\D", "", s or "")
    return d[-9:] if len(d) >= 9 else d


# ------------------------------------------------------------------ contacts (names for numbers / e-mails)
class Contacts:
    """Names from the iPhone phone book (Calls app) and iCloud contacts (Calendar app cache)."""

    def __init__(self):
        self.by_phone = {}
        self.by_mail = {}
        self.people = []     # (name, [phones], [mails])
        self._stamp = None

    def refresh(self):
        stamp = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in (CALLS_CONTACTS, CAL_CACHE))
        if stamp == self._stamp:
            return
        self._stamp = stamp
        people = {}
        d = _json(CALLS_CONTACTS) or {}
        for c in d.get("contacts", []) if isinstance(d, dict) else []:
            name = (c.get("name") or "").strip()
            if name:
                p = people.setdefault(name.lower(), [name, set(), set()])
                for n in c.get("numbers", []):
                    # entries are plain strings or [label, number] / [number, label] pairs
                    if isinstance(n, (list, tuple)):
                        n = next((x for x in n if isinstance(x, str) and len(_digits(x)) >= 6), "")
                    if isinstance(n, str) and n:
                        p[1].add(n)
        cal = _json(CAL_CACHE) or {}
        for book in (cal.get("cards") or {}).values():
            for entry in (book or {}).values():
                text = entry[1] if isinstance(entry, list) and len(entry) > 1 else ""
                m = re.search(r"(?m)^FN[^:]*:(.+)$", text or "")
                if not m:
                    continue
                name = m.group(1).strip().replace("\\,", ",")
                p = people.setdefault(name.lower(), [name, set(), set()])
                p[1].update(x.strip() for x in re.findall(r"(?m)^(?:item\d+\.)?TEL[^:]*:(.+)$", text))
                p[2].update(x.strip().lower() for x in re.findall(r"(?m)^(?:item\d+\.)?EMAIL[^:]*:(.+)$", text))
        self.people = [(n, sorted(ph), sorted(ml)) for n, ph, ml in people.values()]
        self.by_phone = {_digits(ph): n for n, phs, _ in self.people for ph in phs if _digits(ph)}
        self.by_mail = {m: n for n, _, mls in self.people for m in mls}

    def name(self, addr):
        if not addr:
            return ""
        if "@" in addr:
            return self.by_mail.get(addr.lower(), addr)
        return self.by_phone.get(_digits(addr), addr)


CONTACTS = Contacts()


# ------------------------------------------------------------------ mail
def mail_db():
    files = sorted(glob.glob(MAIL_DB_GLOB), key=os.path.getmtime, reverse=True)
    return files[0] if files else None


def mail_account():
    d = _json(MAIL_SETTINGS) or {}
    return d.get("email") if isinstance(d, dict) else None


def display_name():
    d = _json(MAIL_SETTINGS) or {}
    return (d.get("display_name") or "").strip() if isinstance(d, dict) else ""


def mail_summary(limit=4):
    path = mail_db()
    if not path:
        return None
    try:
        db = _ro(path)
        unread = db.execute("SELECT count(*) FROM messages WHERE folder='INBOX' AND flags NOT LIKE '%\\Seen%' "
                            "AND flags NOT LIKE '%\\Deleted%'").fetchone()[0]
        rows = db.execute("SELECT uid, from_name, from_addr, subject, idate FROM messages WHERE folder='INBOX' "
                          "AND flags NOT LIKE '%\\Seen%' AND flags NOT LIKE '%\\Deleted%' "
                          "ORDER BY idate DESC LIMIT ?", (limit,)).fetchall()
        if not rows:
            rows = db.execute("SELECT uid, from_name, from_addr, subject, idate FROM messages WHERE folder='INBOX' "
                              "ORDER BY idate DESC LIMIT ?", (limit,)).fetchall()
        db.close()
    except sqlite3.Error:
        return None
    return {"unread": unread,
            "items": [{"uid": u, "from": (n or a or "").strip(), "subject": s or "", "time": t}
                      for u, n, a, s, t in rows]}


def mail_search(q, limit=5):
    path = mail_db()
    if not path or not q:
        return []
    like = "%" + q.replace("%", "").replace("_", "") + "%"
    try:
        db = _ro(path)
        rows = db.execute("SELECT from_name, from_addr, subject, idate, folder FROM messages WHERE "
                          "(subject LIKE ? OR from_name LIKE ? OR from_addr LIKE ?) AND folder NOT IN "
                          "('Trash','Deleted Messages','Junk') ORDER BY idate DESC LIMIT ?",
                          (like, like, like, limit)).fetchall()
        db.close()
    except sqlite3.Error:
        return []
    return [{"from": (n or a or "").strip(), "addr": a or "", "subject": s or "", "time": t, "folder": f}
            for n, a, s, t, f in rows]


# ------------------------------------------------------------------ calendar (+ reminders)
_cal_memo = {"stamp": None, "events": [], "todos": []}
_cal_lock = threading.Lock()


def _to_local(v):
    if isinstance(v, datetime):
        return v.astimezone() if v.tzinfo else v.astimezone()
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day).astimezone()
    return None


def _expand(ev, start, end):
    """(start, end, allday) occurrences of a VEVENT overlapping [start, end)."""
    from dateutil import rrule as du_rrule
    ds = ev.get("DTSTART")
    if ds is None:
        return []
    ds = ds.dt
    allday = not isinstance(ds, datetime)
    if ev.get("DTEND") is not None:
        dur = ev.get("DTEND").dt - ds
    elif ev.get("DURATION") is not None:
        dur = ev.get("DURATION").dt
    else:
        dur = timedelta(days=1) if allday else timedelta(0)
    first = _to_local(ds)
    starts = []
    rr = ev.get("RRULE")
    if rr is None:
        starts = [first]
    else:
        try:
            rule_text = rr.to_ical().decode()
            if allday:
                # dateutil needs a naive DTSTART together with a naive UNTIL
                base = datetime(ds.year, ds.month, ds.day)
                rule_text = re.sub(r"UNTIL=(\d{8})T?\d*Z?", r"UNTIL=\1T235959", rule_text)
            else:
                base = ds if ds.tzinfo else ds.astimezone()
                rule_text = re.sub(r"UNTIL=(\d{8})(;|$)", r"UNTIL=\1T235959Z\2", rule_text)
            rule = du_rrule.rrulestr(rule_text, dtstart=base)
            lo = (start - dur - timedelta(days=1))
            hi = end
            if allday:
                lo, hi = lo.replace(tzinfo=None), hi.replace(tzinfo=None)
            starts = [_to_local(s) for s in rule.between(lo, hi, inc=True)]
        except (ValueError, TypeError, AttributeError):
            starts = [first]
        ex = set()
        exd = ev.get("EXDATE")
        for e in (exd if isinstance(exd, list) else [exd] if exd is not None else []):
            for d in getattr(e, "dts", []):
                lv = _to_local(d.dt)
                if lv:
                    ex.add(lv.replace(second=0, microsecond=0))
        starts = [s for s in starts if s.replace(second=0, microsecond=0) not in ex]
    out = []
    for s in starts:
        e = s + dur
        if s < end and (e > start or (e == s and s >= start)):
            out.append((s, e, allday))
    return out


def _calendar_load(days=8):
    with _cal_lock:
        return _calendar_load_locked(days)


def _calendar_load_locked(days):
    stamp = os.path.getmtime(CAL_CACHE) if os.path.exists(CAL_CACHE) else None
    now = datetime.now().astimezone()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    key = (stamp, day0.date())
    if key == _cal_memo["stamp"]:
        return _cal_memo
    _cal_memo["stamp"] = key
    _cal_memo["events"], _cal_memo["todos"] = [], []
    if stamp is None:
        return _cal_memo
    try:
        import icalendar
    except ImportError:
        return _cal_memo
    cal = _json(CAL_CACHE) or {}
    cals = cal.get("calendars") or {}
    start, end = day0, day0 + timedelta(days=days)
    events, todos = [], []
    for cal_url, objs in (cal.get("objects") or {}).items():
        meta = cals.get(cal_url) or {}
        color = meta.get("color") or "#22d3ee"
        cname = meta.get("name") or ""
        overrides = {}
        parsed = []
        for entry in (objs or {}).values():
            text = entry[1] if isinstance(entry, list) and len(entry) > 1 else None
            if not text:
                continue
            try:
                parsed.append(icalendar.Calendar.from_ical(text))
            except (ValueError, KeyError, IndexError):
                continue
        for c in parsed:
            for ev in c.walk("VEVENT"):
                if ev.get("RECURRENCE-ID") is not None:
                    rid = _to_local(ev.get("RECURRENCE-ID").dt)
                    if rid:
                        overrides.setdefault(str(ev.get("UID")), set()).add(rid.replace(second=0, microsecond=0))
        for c in parsed:
            for ev in c.walk("VEVENT"):
                uid = str(ev.get("UID"))
                skip = overrides.get(uid, set()) if ev.get("RECURRENCE-ID") is None else set()
                try:
                    occ = _expand(ev, start, end)
                except Exception:   # malformed event: ignore it rather than lose the tile
                    continue
                for s, e, allday in occ:
                    if s.replace(second=0, microsecond=0) in skip:
                        continue
                    events.append({"title": str(ev.get("SUMMARY") or ""), "start": s.timestamp(), "end": e.timestamp(),
                                   "allday": allday, "calendar": cname, "color": color,
                                   "location": str(ev.get("LOCATION") or "")})
            for td in c.walk("VTODO"):
                status = str(td.get("STATUS") or "").upper()
                if status in ("COMPLETED", "CANCELLED") or td.get("COMPLETED") is not None:
                    continue
                due = td.get("DUE")
                due_ts = _to_local(due.dt).timestamp() if due is not None and _to_local(due.dt) else None
                todos.append({"title": str(td.get("SUMMARY") or ""), "due": due_ts, "list": cname})
    events.sort(key=lambda e: (e["start"], not e["allday"]))
    todos.sort(key=lambda t: (t["due"] is None, t["due"] or 0))
    _cal_memo["events"], _cal_memo["todos"] = events, todos
    return _cal_memo


def calendar_summary(days=8):
    if not os.path.exists(CAL_CACHE):
        return None
    m = _calendar_load(days)
    now = time.time()
    upcoming = [e for e in m["events"] if e["end"] > now or (e["allday"] and e["end"] >= now - 1)]
    return {"events": upcoming, "todos": m["todos"]}


def calendar_search(q, limit=5):
    if not q or not os.path.exists(CAL_CACHE):
        return []
    ql = q.lower()
    m = _calendar_load()
    return [e for e in m["events"] if ql in e["title"].lower() or ql in e["location"].lower()][:limit]


# ------------------------------------------------------------------ messages (iMessage / SMS over Bluetooth)
def messages_summary(limit=4):
    if not os.path.exists(MSG_DB):
        return None
    CONTACTS.refresh()
    try:
        db = _ro(MSG_DB)
        unread = db.execute("SELECT count(*) FROM messages WHERE read=0 AND outgoing=0 AND deleted=0").fetchone()[0]
        rows = db.execute("SELECT m.addr, m.text, m.ts, m.outgoing, m.read FROM messages m JOIN "
                          "(SELECT addr, max(ts) AS mts FROM messages WHERE deleted=0 GROUP BY addr) l "
                          "ON m.addr=l.addr AND m.ts=l.mts WHERE m.deleted=0 "
                          "ORDER BY m.ts DESC LIMIT ?", (limit,)).fetchall()
        db.close()
    except sqlite3.Error:
        return None
    return {"unread": unread,
            "items": [{"who": CONTACTS.name(a), "text": t or "", "time": ts, "outgoing": bool(o), "read": bool(r)}
                      for a, t, ts, o, r in rows]}


def messages_search(q, limit=5):
    if not q or not os.path.exists(MSG_DB):
        return []
    CONTACTS.refresh()
    like = "%" + q.replace("%", "").replace("_", "") + "%"
    try:
        db = _ro(MSG_DB)
        rows = db.execute("SELECT addr, text, ts FROM messages WHERE deleted=0 AND text LIKE ? "
                          "ORDER BY ts DESC LIMIT ?", (like, limit)).fetchall()
        db.close()
    except sqlite3.Error:
        return []
    return [{"who": CONTACTS.name(a), "text": t or "", "time": ts} for a, t, ts in rows]


# ------------------------------------------------------------------ calls
def calls_summary(limit=3, missed_days=2):
    d = _json(CALLS_RECENTS)
    if not isinstance(d, dict):
        return None
    items = sorted(d.get("items") or [], key=lambda i: -(i.get("time") or 0))
    since = time.time() - missed_days * 86400
    missed = [i for i in items if i.get("type") == "missed" and (i.get("time") or 0) >= since]
    return {"missed": len(missed),
            "items": [{"who": i.get("name") or i.get("number") or "", "number": i.get("number") or "",
                       "type": i.get("type") or "", "time": i.get("time") or 0} for i in items[:limit]]}


# ------------------------------------------------------------------ photos (newest cached thumbnails)
def photos_summary(limit=8):
    if not os.path.isdir(PHOTOS_THUMBS):
        return None
    try:
        files = [e for e in os.scandir(PHOTOS_THUMBS) if e.is_file() and e.stat().st_size > 0]
    except OSError:
        return None
    files.sort(key=lambda e: e.stat().st_mtime, reverse=True)
    return {"thumbs": [e.path for e in files[:limit]]}


def photos_signed_in():
    try:
        return os.path.isdir(PHOTOS_SESSION) and any(os.scandir(PHOTOS_SESSION))
    except OSError:
        return False


# ------------------------------------------------------------------ music
def music_last_played():
    try:
        with open(MUSIC_HISTORY, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4096))
            lines = f.read().decode("utf-8", "replace").strip().splitlines()
        d = json.loads(lines[-1])
        return {"title": d.get("title") or "", "artist": d.get("artist") or "", "album": d.get("album") or ""}
    except (OSError, ValueError, IndexError):
        return None


def music_search(q, limit=4):
    if not q or not os.path.exists(MUSIC_HISTORY):
        return []
    ql = q.lower()
    seen, out = set(), []
    try:
        with open(MUSIC_HISTORY, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError:
        return []
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        t, a = d.get("title") or "", d.get("artist") or ""
        if (ql in t.lower() or ql in a.lower()) and (t, a) not in seen:
            seen.add((t, a))
            out.append({"title": t, "artist": a})
            if len(out) >= limit:
                break
    return out


WEATHER_WIDGET = os.path.join(CACHE, "linux-weather-near-you", "widget.json")


def weather_summary():
    """Current weather exported by Weather Near You for its widgets (widget.json)."""
    d = _json(WEATHER_WIDGET)
    if not isinstance(d, dict) or not isinstance(d.get("current"), dict):
        return None
    return d


def contacts_search(q, limit=5):
    if not q:
        return []
    CONTACTS.refresh()
    ql = q.lower()
    return [{"name": n, "phones": ph, "mails": ml} for n, ph, ml in CONTACTS.people if ql in n.lower()][:limit]

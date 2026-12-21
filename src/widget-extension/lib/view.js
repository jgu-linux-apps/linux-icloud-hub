// SPDX-License-Identifier: GPL-3.0-or-later
// What the widget shows, from the snapshot the hub writes (~/.cache/linux-icloud-hub/widget.json).
// Pure functions (no Shell, no St): the extension builds the actors from present()'s result.

export const FORMAT = 1;
export const STALE_SECONDS = 15 * 60;

// also for a snapshot written by an older hub, which has fewer strings
export const FALLBACK = {
    pl: {mail: 'Poczta', calendar: 'Kalendarz', nodata: 'Uruchom Linux iCloud Hub, aby zobaczyć pocztę i kalendarz',
        open_mail: 'Otwórz Pocztę', open_cal: 'Otwórz Kalendarz', open_hub: 'Otwórz Linux iCloud Hub',
        size: 'Rozmiar', small: 'Mały', medium: 'Średni', hide: 'Ukryj widżet',
        view: 'Widok', both: 'Poczta i Kalendarz', only_mail: 'Tylko Poczta', only_cal: 'Tylko Kalendarz',
        view_today: 'Dzisiaj', upcoming: 'Nadchodzące', of: '%d z %d', noday: 'Brak wydarzeń tego dnia',
        notoday: 'Dziś nie ma już wydarzeń', unread_n: 'Nieprzeczytane: %d', nounread: 'Brak nieprzeczytanych',
        days_long: ['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela'],
        months: ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września',
            'października', 'listopada', 'grudnia']},
    en: {mail: 'Mail', calendar: 'Calendar', nodata: 'Start Linux iCloud Hub to see your mail and calendar here',
        open_mail: 'Open Mail', open_cal: 'Open Calendar', open_hub: 'Open Linux iCloud Hub',
        size: 'Size', small: 'Small', medium: 'Medium', hide: 'Hide widget',
        view: 'View', both: 'Mail and Calendar', only_mail: 'Mail only', only_cal: 'Calendar only',
        view_today: 'Today', upcoming: 'Upcoming', of: '%d of %d', noday: 'No events on this day',
        notoday: 'No more events today', unread_n: 'Unread: %d', nounread: 'No unread mail',
        days_long: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
        months: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
            'October', 'November', 'December']},
};

/** The views, with the string that names each one in the menu. */
export const VIEWS = {both: 'both', mail: 'only_mail', calendar: 'only_cal', today: 'view_today'};

// heading: a clicked day gets a line with its date, which takes the place of one event
export const LIMITS = {small: {mail: 2, events: 2, today: 2, heading: false},
    medium: {mail: 4, events: 4, today: 3, heading: true}};

/** The parsed snapshot, or null when it is missing, damaged or of another format. */
export function parse(text) {
    let s;
    try {
        s = JSON.parse(text);
    } catch (e) {
        return null;
    }
    if (!s || typeof s !== 'object' || s.format !== FORMAT || typeof s.strings !== 'object')
        return null;
    return s;
}

export function fill(template, ...values) {
    let i = 0;
    return String(template ?? '').replace(/%[sd]/g, () => String(values[i++] ?? ''));
}

const pad = n => String(n).padStart(2, '0');
export const hhmm = d => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
const dayIndex = d => (d.getDay() + 6) % 7;          // Monday = 0, like the hub's strings.days
const midnight = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const daysBetween = (a, b) => Math.round((midnight(b) - midnight(a)) / 86400000);

/** A safe CSS colour from the calendar (only #rgb… hex), else the accent. */
export function safeColor(c) {
    return /^#[0-9a-fA-F]{3,8}$/.test(c ?? '') ? c : '#7c5cff';
}

/** "today 10:00", "tomorrow 13:00", "Tue 16:00", "Thu · all day", like the hub's Calendar tile. */
export function eventWhen(e, now, S) {
    const start = new Date(e.start * 1000);
    const diff = daysBetween(now, start);
    const day = diff <= 0 ? S.today : diff === 1 ? S.tomorrow : (S.days ?? [])[dayIndex(start)] ?? '';
    return e.allday ? `${day} · ${S.allday}` : `${day} ${hhmm(start)}`;
}

/** A key for one calendar day, local time. */
export const dayKey = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** "Tuesday, December 22" / "wtorek, 22 grudnia", like the hub's Today page. */
export function longDate(d, S, lang) {
    const day = (S.days_long ?? S.days ?? [])[dayIndex(d)] ?? '';
    const month = (S.months ?? [])[d.getMonth()] ?? '';
    return lang === 'pl' ? `${day}, ${d.getDate()} ${month}` : `${day}, ${month} ${d.getDate()}`;
}

const dayStart = (d, plus = 0) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + plus).getTime() / 1000;

/** Does the event take place (also partly) on the day d? */
export function onDay(e, d) {
    const from = dayStart(d), to = dayStart(d, 1);
    return e.start < to && (e.end > from || (e.end === e.start && e.start >= from));
}

/** The event's hours on the day d: "09:00–10:00"; an open side when it began earlier or ends later. */
export function dayHours(e, d, S) {
    const from = dayStart(d), to = dayStart(d, 1);
    const before = e.start < from, after = e.end > to;
    if (e.allday || (before && after))
        return S.allday;
    const start = hhmm(new Date(e.start * 1000)), end = hhmm(new Date(e.end * 1000));
    if (e.start === e.end)
        return start;
    return `${before ? '' : start}–${after ? '' : end}`;
}

/** "3 min", "2 h", "1 d" with the hub's strings. */
export function age(seconds, S) {
    const min = Math.max(1, Math.round(seconds / 60));
    if (min < 60)
        return fill(S.min, min);
    const h = Math.round(min / 60);
    return h < 48 ? fill(S.h, h) : fill(S.d, Math.round(h / 24));
}

/**
 * What to show: {view, mail, cal, today, footer, stale, dark, strings}, or null without a snapshot.
 * now is a Date; systemDark is the desktop's own light/dark; view is a key of VIEWS;
 * day is the clicked day's dayKey(), ignored when it is not one of the 7 days shown.
 */
export function present(snap, now, size, systemDark, {view = 'both', day = null} = {}) {
    if (!snap)
        return null;
    const S = {...FALLBACK[snap.lang] ?? FALLBACK.en, ...snap.strings};
    const lim = LIMITS[size] ?? LIMITS.medium;
    const nowSec = Math.floor(now.getTime() / 1000);

    const m = snap.mail ?? {};
    const mail = {state: m.state ?? 'nodata', unread: m.unread ?? 0,
        items: (m.items ?? []).slice(0, lim.mail).map(it => ({uid: it.uid ?? 0, from: it.from ?? '',
            subject: it.subject ?? '', when: it.when ?? ''}))};

    const c = snap.cal ?? {};
    const upcoming = (c.events ?? []).filter(e => e.end > nowSec);
    const row = (e, when) => ({title: e.title || S.notitle, when, color: safeColor(e.color)});
    const strip = [];
    let picked = null;
    for (let i = 0; i < 7; i++) {
        const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + i);
        const key = dayKey(d);
        if (key === day)
            picked = d;
        strip.push({key, name: (S.days ?? [])[dayIndex(d)] ?? '', num: d.getDate(), today: i === 0,
            selected: key === day, busy: upcoming.some(e => onDay(e, d))});
    }
    // slots: how many lines the list always takes, so a click on a day does not resize the widget
    const cal = {state: c.state ?? 'nodata', strip, selected: picked ? day : null, heading: null, count: null,
        slots: lim.events, empty: S.noevents};
    if (picked) {
        const all = upcoming.filter(e => onDay(e, picked));
        if (lim.heading) {
            cal.heading = longDate(picked, S, snap.lang);
            cal.slots--;
        }
        cal.events = all.slice(0, cal.slots).map(e => row(e, dayHours(e, picked, S)));
        if (all.length > cal.slots)
            cal.count = fill(S.of, cal.slots, all.length);
        cal.empty = strip[0].selected ? S.notoday : S.noday;
    } else {
        cal.events = upcoming.slice(0, lim.events).map(e => row(e, eventWhen(e, now, S)));
    }

    const rest = upcoming.filter(e => onDay(e, now));
    const senders = [...new Set(mail.items.map(it => it.from).filter(Boolean))].slice(0, 2).join(', ');
    const today = {title: longDate(now, S, snap.lang), empty: S.notoday,
        events: rest.slice(0, lim.today).map(e => row(e, dayHours(e, now, S))),
        count: rest.length > lim.today ? fill(S.of, lim.today, rest.length) : null,
        unread: mail.unread ? fill(S.unread_n, mail.unread) : S.nounread, senders: mail.unread ? senders : ''};

    const ageS = Math.max(0, nowSec - (snap.fetched ?? 0));
    const stale = ageS > STALE_SECONDS;
    const footer = stale ? fill(S.updated, fill(S.ago, age(ageS, S)))
        : fill(S.updated, hhmm(new Date((snap.fetched ?? nowSec) * 1000)));
    const dark = snap.mode === 'dark' ? true : snap.mode === 'light' ? false : systemDark;
    return {view: Object.hasOwn(VIEWS, view) ? view : 'both', mail, cal, today, footer, stale, dark, strings: S};
}

/** Where the widget goes: the saved spot kept inside the area, or the area's top right corner. */
export function place(saved, w, h, area, margin = 48) {
    const fits = saved && saved.x >= 0 && saved.y >= 0;
    let x = fits ? saved.x : area.x + area.width - w - margin;
    let y = fits ? saved.y : area.y + margin;
    x = Math.min(Math.max(x, area.x), area.x + area.width - w);
    y = Math.min(Math.max(y, area.y), area.y + area.height - h);
    return {x: Math.round(x), y: Math.round(y)};
}

/** The work area holding point p, else the primary one. */
export function areaFor(p, areas, primary = 0) {
    if (p && p.x >= 0 && p.y >= 0) {
        const hit = areas.find(a => p.x >= a.x && p.x < a.x + a.width && p.y >= a.y && p.y < a.y + a.height);
        if (hit)
            return hit;
    }
    return areas[primary] ?? areas[0];
}

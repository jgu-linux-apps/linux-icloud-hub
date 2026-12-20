// SPDX-License-Identifier: GPL-3.0-or-later
// What the widget shows, from the snapshot the hub writes (~/.cache/linux-icloud-hub/widget.json).
// Pure functions (no Shell, no St): the extension builds the actors from present()'s result.

export const FORMAT = 1;
export const STALE_SECONDS = 15 * 60;

export const FALLBACK = {
    pl: {mail: 'Poczta', calendar: 'Kalendarz', nodata: 'Uruchom Linux iCloud Hub, aby zobaczyć pocztę i kalendarz',
        open_mail: 'Otwórz Pocztę', open_cal: 'Otwórz Kalendarz', open_hub: 'Otwórz Linux iCloud Hub',
        size: 'Rozmiar', small: 'Mały', medium: 'Średni', hide: 'Ukryj widżet'},
    en: {mail: 'Mail', calendar: 'Calendar', nodata: 'Start Linux iCloud Hub to see your mail and calendar here',
        open_mail: 'Open Mail', open_cal: 'Open Calendar', open_hub: 'Open Linux iCloud Hub',
        size: 'Size', small: 'Small', medium: 'Medium', hide: 'Hide widget'},
};

export const LIMITS = {small: {mail: 2, events: 2, strip: false}, medium: {mail: 4, events: 4, strip: true}};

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

/** "3 min", "2 h", "1 d" with the hub's strings. */
export function age(seconds, S) {
    const min = Math.max(1, Math.round(seconds / 60));
    if (min < 60)
        return fill(S.min, min);
    const h = Math.round(min / 60);
    return h < 48 ? fill(S.h, h) : fill(S.d, Math.round(h / 24));
}

/**
 * The view for a size: {mail, cal, footer, stale, dark} or null without a snapshot.
 * now is a Date; systemDark is the desktop's own light/dark.
 */
export function present(snap, now, size, systemDark) {
    if (!snap)
        return null;
    const S = snap.strings;
    const lim = LIMITS[size] ?? LIMITS.medium;
    const nowSec = Math.floor(now.getTime() / 1000);

    const m = snap.mail ?? {};
    const mail = {state: m.state ?? 'nodata', unread: m.unread ?? 0,
        items: (m.items ?? []).slice(0, lim.mail).map(it => ({from: it.from ?? '', subject: it.subject ?? '',
            when: it.when ?? ''}))};

    const c = snap.cal ?? {};
    const upcoming = (c.events ?? []).filter(e => e.end > nowSec);
    const busy = new Set(upcoming.map(e => daysBetween(now, new Date(e.start * 1000))));
    const days = [];
    for (let i = 0; i < 7; i++) {
        const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + i);
        days.push({name: (S.days ?? [])[dayIndex(d)] ?? '', num: d.getDate(), today: i === 0,
            busy: busy.has(i) || (i === 0 && [...busy].some(b => b < 0))});
    }
    const cal = {state: c.state ?? 'nodata', strip: lim.strip ? days : null,
        events: upcoming.slice(0, lim.events).map(e => ({title: e.title || S.notitle, when: eventWhen(e, now, S),
            color: safeColor(e.color)}))};

    const ageS = Math.max(0, nowSec - (snap.fetched ?? 0));
    const stale = ageS > STALE_SECONDS;
    const footer = stale ? fill(S.updated, fill(S.ago, age(ageS, S)))
        : fill(S.updated, hhmm(new Date((snap.fetched ?? nowSec) * 1000)));
    const dark = snap.mode === 'dark' ? true : snap.mode === 'light' ? false : systemDark;
    return {mail, cal, footer, stale, dark, strings: S};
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

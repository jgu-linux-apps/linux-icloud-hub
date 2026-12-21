// node tests/test_widget_view.mjs  – checks the widget's pure view logic (lib/view.js)
import assert from 'node:assert/strict';
import * as V from '../widget-extension/lib/view.js';

const S = {mail: 'Mail', calendar: 'Calendar', unread: 'unread in Inbox', today: 'today', tomorrow: 'tomorrow',
    allday: 'all day', notitle: '(no title)', days: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
    updated: 'Updated %s', noday: 'no day', notoday: 'no more',
    of: '%d of %d', unread_n: 'Unread: %d', nounread: 'No unread',
    days_long: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
    months: ['January', '', '', '', '', '', '', '', '', '', 'November', 'December'], ago: '%s ago', min: '%d min', h: '%d h', d: '%d d', noevents: 'none'};
const now = new Date(2026, 11, 20, 9, 41);          // Sunday
const t = (d, h, m = 0) => Math.floor(new Date(2026, 11, d, h, m).getTime() / 1000);
const nowS = Math.floor(now.getTime() / 1000);
const snap = {format: 1, lang: 'en', mode: 'auto', fetched: nowS - 60, strings: S,
    mail: {state: 'ok', unread: 3, items: [1, 2, 3, 4, 5].map(i => ({uid: 100 + i, from: `F${i}`, subject: `S${i}`, when: '09:00'}))},
    cal: {state: 'ok', events: [
        {title: 'Past', start: t(20, 7), end: t(20, 8), allday: false, color: '#ff0000'},
        {title: 'Stand-up', start: t(20, 10), end: t(20, 11), allday: false, color: '#2f80ed'},
        {title: 'Lunch', start: t(21, 13), end: t(21, 14), allday: false, color: 'red; x: y'},
        {title: '', start: t(22, 16), end: t(22, 17), allday: false, color: '#34c759'},
        {title: 'Eve', start: t(24, 0), end: t(25, 0), allday: true, color: '#ff9f0a'},
        {title: 'Fifth', start: t(25, 9), end: t(25, 10), allday: false, color: ''}]}};

assert.equal(V.parse('{broken'), null);
assert.equal(V.parse('{"format":2,"strings":{}}'), null);
assert.ok(V.parse(JSON.stringify(snap)));

const v = V.present(snap, now, 'medium', false);
assert.equal(v.mail.items.length, 4);
assert.deepEqual(v.cal.events.map(e => e.title), ['Stand-up', 'Lunch', '(no title)', 'Eve']);
assert.deepEqual(v.cal.events.map(e => e.when), ['today 10:00', 'tomorrow 13:00', 'Tue 16:00', 'Thu · all day']);
assert.equal(v.cal.events[1].color, '#7c5cff');          // unsafe colour replaced
assert.deepEqual(v.cal.strip.map(d => d.name), ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']);
assert.deepEqual(v.cal.strip.map(d => d.busy), [true, true, true, false, true, true, false]);
assert.equal(v.footer, 'Updated 09:40');
assert.equal(v.stale, false);
assert.equal(v.dark, false);

const s = V.present(snap, now, 'small', true);
assert.equal(s.mail.items.length, 2);
assert.equal(s.cal.events.length, 2);
assert.equal(s.cal.strip.length, 7);                  // the days are clickable in the small size too
assert.equal(s.dark, true);
assert.equal(V.present({...snap, mode: 'light'}, now, 'small', true).dark, false);

const old = V.present({...snap, fetched: nowS - 3 * 3600}, now, 'medium', false);
assert.equal(old.stale, true);
assert.equal(old.footer, 'Updated 3 h ago');
// next day: yesterday's "today" event is gone, "tomorrow" became "today"
const next = V.present(snap, new Date(2026, 11, 21, 8), 'medium', false);
assert.deepEqual(next.cal.events.map(e => e.when).slice(0, 2), ['today 13:00', 'tomorrow 16:00']);

assert.deepEqual(V.place({x: -1, y: -1}, 600, 300, {x: 0, y: 32, width: 1280, height: 688}), {x: 632, y: 80});
assert.deepEqual(V.place({x: 5000, y: 5000}, 600, 300, {x: 0, y: 32, width: 1280, height: 688}), {x: 680, y: 420});
// ---- a clicked day
const ev = (title, start, end, allday = false) => ({title, start, end, allday, color: '#0088ff'});
const busy = {...snap, cal: {state: 'ok', events: [
    ev('Trip', t(21, 20), t(23, 9)), ev('A', t(22, 9), t(22, 10)), ev('B', t(22, 12), t(22, 13)),
    ev('Ping', t(22, 14), t(22, 14)), ev('Late', t(22, 22), t(23, 0)), ev('Eve', t(24, 0), t(25, 0), true)]}};
const d22 = V.present(busy, now, 'medium', false, {day: '2026-12-22'}).cal;
assert.equal(d22.selected, '2026-12-22');
assert.deepEqual(d22.strip.map(d => d.selected), [false, false, true, false, false, false, false]);
assert.equal(d22.heading, 'Tuesday, December 22');
assert.equal(d22.slots, 3);                                // the heading takes one of the 4 lines
assert.deepEqual(d22.events.map(e => `${e.title} ${e.when}`), ['Trip all day', 'A 09:00–10:00', 'B 12:00–13:00']);
assert.equal(d22.count, '3 of 5');
const day = (k, size = 'medium') => V.present(busy, now, size, false, {day: `2026-12-${k}`}).cal;
assert.deepEqual(day(21).events.map(e => e.when), ['20:00–']);
assert.deepEqual(day(23).events.map(e => e.when), ['–09:00']);          // 'Late' ended at midnight sharp
assert.deepEqual(day(24).events.map(e => e.when), ['all day']);
assert.deepEqual([day(25).events.length, day(25).empty, day(20).empty], [0, 'no day', 'no more']);
assert.deepEqual([day(22, 'small').heading, day(22, 'small').slots, day(22, 'small').count], [null, 2, '2 of 5']);
assert.deepEqual(day(21).strip.map(d => d.busy), [false, true, true, true, true, false, false]);
assert.equal(day(30).selected, null);                      // not one of the 7 days: the upcoming list
assert.equal(day(30).heading, null);
assert.equal(day(30).events.length, 4);
assert.equal(V.dayHours(ev('Ping', t(22, 14), t(22, 14)), new Date(2026, 11, 22), S), '14:00');
assert.equal(V.dayHours(ev('Late', t(22, 22), t(23, 0)), new Date(2026, 11, 22), S), '22:00–00:00');
// a clicked day that has passed is forgotten
assert.equal(V.present(busy, new Date(2026, 11, 23, 8), 'medium', false, {day: '2026-12-22'}).cal.selected, null);
assert.equal(V.longDate(new Date(2026, 11, 22), {days_long: S.days_long, months: S.months}, 'pl'), 'Tuesday, 22 December');

// ---- views
assert.equal(v.view, 'both');
assert.equal(V.present(snap, now, 'medium', false, {view: 'mail'}).view, 'mail');
assert.equal(V.present(snap, now, 'medium', false, {view: 'constructor'}).view, 'both');
assert.equal(v.mail.items[0].uid, 101);
assert.equal(v.today.title, 'Sunday, December 20');
assert.deepEqual(v.today.events.map(e => `${e.title} ${e.when}`), ['Stand-up 10:00–11:00']);
assert.deepEqual([v.today.unread, v.today.senders, v.today.count], ['Unread: 3', 'F1, F2', null]);
const none = V.present({...snap, mail: {state: 'ok', unread: 0, items: snap.mail.items}}, now, 'medium', false);
assert.deepEqual([none.today.unread, none.today.senders], ['No unread', '']);
// a snapshot of hub 0.4.1 (no new strings, no uid) still works
const {of, noday, notoday, unread_n, nounread, days_long, months, ...oldS} = S;
const oldSnap = V.present({...busy, strings: oldS, mail: {state: 'ok', unread: 1, items: [{from: 'F', subject: 'S'}]}},
    now, 'medium', false, {view: 'today', day: '2026-12-22'});
assert.equal(oldSnap.mail.items[0].uid, 0);
assert.equal(oldSnap.strings.view, 'View');
for (const text of [oldSnap.cal.heading, oldSnap.cal.count, oldSnap.cal.empty, oldSnap.today.title, oldSnap.today.unread])
    assert.ok(text && !/undefined|null/.test(text), String(text));

console.log('view.js: all checks passed');

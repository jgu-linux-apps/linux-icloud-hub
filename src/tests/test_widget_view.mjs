// node tests/test_widget_view.mjs  – checks the widget's pure view logic (lib/view.js)
import assert from 'node:assert/strict';
import * as V from '../widget-extension/lib/view.js';

const S = {mail: 'Mail', calendar: 'Calendar', unread: 'unread in Inbox', today: 'today', tomorrow: 'tomorrow',
    allday: 'all day', notitle: '(no title)', days: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
    updated: 'Updated %s', ago: '%s ago', min: '%d min', h: '%d h', d: '%d d', noevents: 'none'};
const now = new Date(2026, 11, 20, 9, 41);          // Sunday
const t = (d, h, m = 0) => Math.floor(new Date(2026, 11, d, h, m).getTime() / 1000);
const nowS = Math.floor(now.getTime() / 1000);
const snap = {format: 1, lang: 'en', mode: 'auto', fetched: nowS - 60, strings: S,
    mail: {state: 'ok', unread: 3, items: [1, 2, 3, 4, 5].map(i => ({from: `F${i}`, subject: `S${i}`, when: '09:00'}))},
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
assert.equal(s.cal.strip, null);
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
console.log('view.js: all checks passed');

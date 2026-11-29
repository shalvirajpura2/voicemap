// node --test frontend/js/tests  (PLAN.md §10). Owner: agent E.
import test from 'node:test';
import assert from 'node:assert/strict';
import { emit, on } from '../bus.js';
import * as navigator from '../nav/navigator.js';
import { lineRoute, straight, offset } from './helpers.js';

const O = [23.0, 72.5];
const route = () => lineRoute(straight(2000, O), [
  { at: 0, type: 'depart' },
  { at: 1000, type: 'turn', modifier: 'left' },
  { at: 2000, type: 'arrive', text: { prepare: 'In 300 metres, your destination is on the left.', approach: 'You have arrived. Your destination is on the left.', now: null, continue: null } },
]);

function rig(t) {
  let clock = 0;
  const said = [], events = [], calls = [];
  const offs = ['nav:offroute', 'nav:rerouted', 'nav:arrived'].map((type) => on(type, (d) => events.push({ type, d })));
  const ctx = {
    now: () => clock, lang: 'en', mode: 'car', destination: { lat: 1, lon: 2, name: 'x' },
    say: (text, o) => said.push({ text, ...o }),
    t: (key) => `<${key}>`,
    api: { route: async (body) => { calls.push(body); return route(); } },
  };
  const fix = (m, east = 0, heading = 0, accuracy_m = 5) => {
    clock += 1000;
    const [lat, lon] = offset(offset(O, 0, m), 90, east);
    emit('gps:fix', { lat, lon, accuracy_m, speed_mps: 10, heading, t: clock });
  };
  t.after(() => { navigator.stop(); offs.forEach((f) => f()); });
  return { ctx, said, events, calls, fix, tick: (ms) => { clock += ms; } };
}

const flush = () => new Promise((r) => setImmediate(r));

test('off-route after 3 fixes reroutes once and resets announcements', async (t) => {
  const r = rig(t);
  navigator.startRoute(route(), r.ctx);
  for (let m = 0; m <= 300; m += 100) r.fix(m);
  r.fix(400, 80);
  r.fix(410, 90);
  assert.equal(r.calls.length, 0, 'two bad fixes is not enough');
  r.fix(420, 100);
  await flush();
  assert.equal(r.calls.length, 1);
  assert.equal(r.calls[0].heading, 0);
  assert.deepEqual(r.calls[0].destination, r.ctx.destination);
  assert.ok(r.said.some((s) => s.text === '<rerouting>'));
  assert.deepEqual(r.events.map((e) => e.type), ['nav:offroute', 'nav:rerouted']);
  assert.equal(navigator.current().progress, null, 'fresh route starts clean');
  // more off fixes inside the debounce don't fire again
  r.fix(430, 110); r.fix(440, 120); r.fix(450, 130);
  await flush();
  assert.equal(r.calls.length, 1);
});

test('network down on reroute says so and retries every 15 s', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval'] });
  const r = rig(t);
  let fail = true;
  r.ctx.api.route = async (body) => { r.calls.push(body); if (fail) throw new TypeError('Failed to fetch'); return route(); };
  navigator.startRoute(route(), r.ctx);
  r.fix(0); r.fix(100, 80); r.fix(110, 90); r.fix(120, 100);
  await flush();
  assert.equal(r.calls.length, 1);
  assert.ok(r.said.some((s) => s.text === '<net_down>'));
  // still off and past the 10 s debounce: the pending retry should be the only attempt
  r.tick(11000);
  r.fix(130, 110); r.fix(140, 120);
  await flush();
  assert.equal(r.calls.length, 1);
  fail = false;
  t.mock.timers.tick(15000);
  await flush();
  assert.equal(r.calls.length, 2);
  assert.equal(r.said.filter((s) => s.text === '<rerouting>').length, 1, 'retry stays quiet');
  assert.ok(r.events.some((e) => e.type === 'nav:rerouted'));
});

test('arrival speaks the side and emits nav:arrived', (t) => {
  const r = rig(t);
  navigator.startRoute(route(), r.ctx);
  for (let m = 0; m <= 1990; m += 10) r.fix(m);
  assert.equal(r.events.filter((e) => e.type === 'nav:arrived').length, 1);
  const last = r.said.at(-1);
  assert.match(last.text, /on the left/);
  assert.equal(last.priority, 3);
  r.fix(2000);
  assert.equal(r.events.filter((e) => e.type === 'nav:arrived').length, 1, 'once only');
});

test('going backwards along the route triggers the wrong way line', (t) => {
  const r = rig(t);
  navigator.startRoute(route(), r.ctx);
  for (let m = 0; m <= 600; m += 100) r.fix(m);
  for (let m = 590; m >= 500; m -= 10) r.fix(m, 0, 180);
  assert.equal(r.said.filter((s) => s.text === '<wrong_way>').length, 1);
});

test('turn lines go through ctx.say with priorities, and survive a broken i18n', (t) => {
  const r = rig(t);
  r.ctx.t = () => { throw new Error('not implemented'); };
  navigator.startRoute(route(), r.ctx);
  for (let m = 0; m <= 1000; m += 10) r.fix(m);
  assert.ok(r.said.some((s) => /^In \d+ metres, turn left\.$/.test(s.text) && s.priority === 2));
  assert.ok(r.said.some((s) => s.text === 'Turn left now.' && s.priority === 3));
});

test('weak gps is said once', (t) => {
  const r = rig(t);
  navigator.startRoute(route(), r.ctx);
  for (let m = 0; m < 50; m += 10) r.fix(m, 0, 0, 80);
  assert.equal(r.said.filter((s) => s.text === '<gps_weak>').length, 1);
});

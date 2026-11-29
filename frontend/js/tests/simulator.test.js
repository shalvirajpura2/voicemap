// node --test frontend/js/tests  (PLAN.md §10). Owner: agent E.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { on } from '../bus.js';
import * as navigator from '../nav/navigator.js';
import * as sim from '../nav/simulator.js';

const fixture = () => JSON.parse(readFileSync(new URL('./fixtures/route_sample.json', import.meta.url)));

function run(t, scenario, api) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'], now: 1_000_000 });
  const said = [], events = [];
  const offs = ['nav:offroute', 'nav:rerouted', 'nav:arrived', 'status'].map((type) => on(type, (d) => events.push({ type, d, at: Date.now() })));
  const route = fixture();
  navigator.startRoute(route, {
    lang: 'en', mode: 'car', api,
    say: (text, o) => said.push({ text, ...o, at: Date.now() }),
  });
  sim.start(route, { speedKmh: 60, noiseM: 3, scenario });
  t.after(() => { sim.stop(); navigator.stop(); offs.forEach((f) => f()); });
  return { route, said, events };
}

const flush = () => new Promise((r) => setImmediate(r));
async function advance(t, secs) {
  for (let k = 0; k < secs; k++) { t.mock.timers.tick(1000); await flush(); }
}

test('normal run: every turn gets prepare + approach, then arrival on the right', async (t) => {
  const { said, events } = run(t, 'normal', { route: async () => assert.fail('no reroute expected') });
  await advance(t, 420);
  const texts = said.map((s) => s.text);
  assert.ok(events.some((e) => e.type === 'nav:arrived'), texts.join('\n'));
  assert.match(texts.at(-1), /on the right/);
  assert.ok(texts.some((x) => /go up the flyover/i.test(x)));
  for (const turn of ['Turn left now, just after the petrol pump.', 'Turn right now onto 132 Ft. Ring Road.', 'Make a U-turn now, when safe.']) {
    assert.equal(texts.filter((x) => x === turn).length, 1, turn);
  }
});

test('wrongturn: reroute is asked for within 10 s of leaving the route', async (t) => {
  const calls = [];
  const { route, said, events } = run(t, 'wrongturn', { route: async (b) => { calls.push({ b, at: Date.now() }); return fixture(); } });
  const leaveAt = 1_000_000 + Math.ceil(route.steps[3].at_m / (60 / 3.6)) * 1000;
  await advance(t, 300);
  assert.ok(calls.length >= 1);
  assert.ok(calls[0].at - leaveAt <= 10000, `took ${(calls[0].at - leaveAt) / 1000} s`);
  assert.ok(said.some((s) => /new route/i.test(s.text)));
  assert.ok(events.some((e) => e.type === 'nav:rerouted'));
});

test('gpsdrop: lost fixes flip the gps chip to warn', async (t) => {
  const { events } = run(t, 'gpsdrop', { route: async () => fixture() });
  await advance(t, 300);
  assert.ok(events.some((e) => e.type === 'status' && e.d.key === 'gps' && e.d.note === 'lost'));
});

test('netdrop: fetch fails for 30 s then comes back', async (t) => {
  const real = globalThis.fetch;
  globalThis.fetch = async () => 'ok';
  t.after(() => { globalThis.fetch = real; });
  const { route } = run(t, 'netdrop', { route: async () => fixture() });
  await advance(t, Math.ceil(route.steps[3].at_m / (60 / 3.6)) + 2);
  await assert.rejects(globalThis.fetch('/api/tts'), /sim netdrop/);
  await advance(t, 31);
  assert.equal(await globalThis.fetch('/api/tts'), 'ok');
});

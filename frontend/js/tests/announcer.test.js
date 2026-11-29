// node --test frontend/js/tests  (PLAN.md §10). Owner: agent E.
import test from 'node:test';
import assert from 'node:assert/strict';
import { decide, liveDistance, distanceWords } from '../nav/announcer.js';
import { snap } from '../nav/progress.js';
import { lineRoute, straight } from './helpers.js';

// drive the route at a fixed speed with 1 Hz fixes, return what was said and where
function drive(route, kmh, opts = {}) {
  const v = kmh / 3.6, g = route.geometry, cum = route.cum_m;
  const announced = new Set(), said = [];
  let hint = null;
  for (let s = 0, t = 0; s <= cum.at(-1); s += v, t += 1000) {
    const k = Math.max(0, cum.findIndex((c) => c >= s) - 1);
    const f = (s - cum[k]) / (cum[k + 1] - cum[k] || 1);
    const lat = g[k][0] + f * (g[k + 1][0] - g[k][0]), lon = g[k][1] + f * (g[k + 1][1] - g[k][1]);
    hint = snap({ lat, lon, speed_mps: v, heading: 0, accuracy_m: 5, t }, route, hint);
    for (const a of decide(hint, route, { mode: 'car', verbosity: 'normal', announced, lang: 'en', ...opts })) {
      announced.add(a.key);
      said.push({ ...a, at: hint.at_m, step: route.steps[+a.key.split(':')[0]] });
    }
  }
  return said;
}

const turnRoute = (extra) => lineRoute(straight(3000), [
  { at: 0, type: 'depart' },
  { at: 1500, type: 'turn', modifier: 'left', text: { prepare: 'In 800 metres, turn left.', approach: 'Turn left now.', now: null, continue: 'Continue straight for 1.5 km.' } },
  { at: 3000, type: 'arrive', text: { prepare: 'In 500 metres, your destination is on the left.', approach: 'You have arrived.', now: null, continue: null } },
], extra);

for (const kmh of [10, 30, 60]) {
  test(`prepare then approach fire once, in order, at ${kmh} km/h`, () => {
    const said = drive(turnRoute(), kmh);
    const keys = said.map((a) => a.key);
    assert.deepEqual(keys, ['1:prepare', '1:approach', '1:continue', '2:prepare'], keys.join());
    const [prep, appr] = said;
    assert.equal(prep.priority, 2);
    assert.equal(appr.priority, 3);
    // A3: approach lands at least 5 s before the turn
    assert.ok((1500 - appr.at) / (kmh / 3.6) >= 5, `approach only ${(1500 - appr.at).toFixed(0)} m out`);
    // prepare re-words its distance to what's actually left
    const n = +prep.text.match(/\d+/)[0];
    assert.ok(Math.abs(n - (1500 - prep.at)) <= 50, `${prep.text} at ${1500 - prep.at} m`);
  });
}

test('chained short legs: second turn skips prepare, approaches come in order', () => {
  const route = lineRoute(straight(2500), [
    { at: 0, type: 'depart' },
    { at: 1000, type: 'turn', modifier: 'left' },
    { at: 1080, type: 'turn', modifier: 'right' },
    { at: 2500, type: 'arrive' },
  ]);
  for (const kmh of [10, 30, 60]) {
    const keys = drive(route, kmh).map((a) => a.key).filter((k) => !k.startsWith('3:'));
    assert.deepEqual(keys, ['1:prepare', '1:approach', '2:approach'], `${kmh}: ${keys}`);
  }
});

test('quiet mode keeps only the urgent lines', () => {
  const said = drive(turnRoute(), 30, { verbosity: 'quiet' });
  assert.deepEqual(said.map((a) => a.key), ['1:approach']);
});

test('flyover ahead says go up, once, in the route language', () => {
  const route = turnRoute({ bridges: [{ start_m: 2200, end_m: 2600, name: 'x', relation: 'on_route' }, { start_m: 2700, end_m: 2900, name: 'y', relation: 'beside_route' }] });
  const br = drive(route, 30, { lang: 'hi' }).filter((a) => a.key.endsWith('bridge'));
  assert.equal(br.length, 2);
  assert.match(br[0].text, /ऊपर/);
  assert.match(br[1].text, /नीचे/);
  assert.ok(br.every((a) => a.priority === 3));
});

test('never speaks for a step behind us', () => {
  const route = turnRoute();
  const progress = { at_m: 3100, off_m: 0, seg_i: 0, step_i: 2, speed_mps: 8, heading: 0, accuracy_m: 5 };
  assert.deepEqual(decide(progress, route, { announced: new Set() }), []);
});

test('weak gps drops the landmark line for the plain one', () => {
  const route = turnRoute();
  route.steps[1].landmark = { name: 'HP petrol pump' };
  route.steps[1].fallback_text = 'Turn left';
  const progress = { at_m: 1450, off_m: 0, seg_i: 0, step_i: 1, speed_mps: 8, heading: 0, accuracy_m: 80 };
  assert.equal(decide(progress, route, { announced: new Set() })[0].text, 'Turn left');
});

test('live distance swaps only the leading distance, in each language', () => {
  assert.equal(liveDistance('In 300 metres, turn left.', 236), 'In 250 metres, turn left.');
  assert.equal(liveDistance('300 मीटर बाद, बाएँ मुड़िए।', 74, 'hi'), '70 मीटर बाद, बाएँ मुड़िए।');
  assert.equal(liveDistance('1.2 કિલોમીટર પછી, ડાબે વળો.', 640, 'gu'), '650 મીટર પછી, ડાબે વળો.');
  assert.equal(liveDistance('In 1.2 kilometres, keep left.', 1460), 'In 1.5 kilometres, keep left.');
  assert.equal(liveDistance('डेढ़ किलोमीटर बाद, बाएँ', 800, 'hi'), '800 मीटर बाद, बाएँ');
  assert.equal(liveDistance('Turn left after the 2nd signal.', 200), 'Turn left after the 2nd signal.');
});

test('distanceWords matches the backend rounding', () => {
  assert.equal(distanceWords(44, 'en'), '40 metres');
  assert.equal(distanceWords(45, 'en'), '50 metres');
  assert.equal(distanceWords(3, 'en'), '10 metres');
  assert.equal(distanceWords(975, 'en'), '1 kilometre');
  assert.equal(distanceWords(1500, 'hi'), 'डेढ़ किलोमीटर');
  assert.equal(distanceWords(2480, 'gu'), 'અઢી કિલોમીટર');
  assert.equal(distanceWords(3210, 'en'), '3.2 kilometres');
});

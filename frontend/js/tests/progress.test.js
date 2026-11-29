// node --test frontend/js/tests  (PLAN.md §10). Owner: agent E.
import test from 'node:test';
import assert from 'node:assert/strict';
import { snap, offset, dist } from '../nav/progress.js';
import { lineRoute } from './helpers.js';

// north 600 m up a flyover, u-turn, back south on the service road 12 m to the east
function flyoverPair() {
  const o = [23.03, 72.53];
  const pts = [];
  for (let m = 0; m <= 600; m += 50) pts.push(offset(o, 0, m));
  const top = offset(offset(o, 0, 600), 90, 12);
  for (let m = 0; m <= 600; m += 50) pts.push(offset(top, 180, m));
  return lineRoute(pts, [{ at: 0, type: 'depart' }, { at: 600, type: 'uturn', modifier: 'uturn' }, { at: 1212, type: 'arrive' }]);
}

test('snap stays on flyover vs service road using window + heading', () => {
  const route = flyoverPair();
  const o = [23.03, 72.53];
  // 7 m east of the flyover = 5 m from the service road, so nearest-only would pick the wrong one
  const p = offset(offset(o, 0, 300), 90, 7);
  const fix = { lat: p[0], lon: p[1], accuracy_m: 8, speed_mps: 10, t: 2000 };
  const hint = { ...snap({ lat: o[0], lon: o[1], heading: 0, speed_mps: 10, t: 1000 }, route), lat: o[0], lon: o[1] };

  const north = snap({ ...fix, heading: 2 }, route, hint);
  assert.ok(north.at_m > 250 && north.at_m < 350, `on flyover, got ${north.at_m}`);
  assert.ok(Math.abs(north.off_m - 7) < 0.5);
  assert.equal(north.step_i, 1);

  const south = snap({ ...fix, heading: 180 }, route, { ...hint, heading: 180 });
  assert.ok(south.at_m > 850 && south.at_m < 950, `on service road, got ${south.at_m}`);
  assert.equal(south.step_i, 2);

  // standing still with no heading at all -> plain nearest
  const blind = snap({ ...fix, heading: null }, route, { ...hint, heading: null, lat: p[0], lon: p[1] });
  assert.ok(blind.at_m > 850, 'no heading -> plain nearest');
});

test('far jump outside the window falls back to a full search', () => {
  const route = flyoverPair();
  const end = route.geometry.at(-1);
  const hint = snap({ lat: route.geometry[0][0], lon: route.geometry[0][1], t: 0 }, route);
  const pr = snap({ lat: end[0], lon: end[1], t: 1000 }, route, { ...hint, seg_i: 0 });
  assert.ok(pr.at_m > 1150);
});

test('speed and heading come from successive fixes when gps leaves them out', () => {
  const route = flyoverPair();
  const a = [23.03, 72.53], b = offset(a, 0, 20);
  const p1 = snap({ lat: a[0], lon: a[1], t: 0 }, route);
  assert.equal(p1.speed_mps, null);
  const p2 = snap({ lat: b[0], lon: b[1], t: 2000, heading: NaN }, route, p1);
  assert.ok(Math.abs(p2.speed_mps - dist(a, b) / 2) < 0.01);
  assert.ok(p2.heading < 1 || p2.heading > 359);
  const c = offset(b, 0, 40);
  const p3 = snap({ lat: c[0], lon: c[1], t: 4000 }, route, p2);
  // ema: 10 + 0.4 * (20 - 10)
  assert.ok(Math.abs(p3.speed_mps - 14) < 0.1, `got ${p3.speed_mps}`);
});

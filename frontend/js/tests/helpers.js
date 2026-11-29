// shared test helpers (not a test file itself)
import { dist, offset, bearing } from '../nav/progress.js';

// route from points; steps = [{at, type, modifier, text?, landmark?}]
export function lineRoute(geometry, steps, extra = {}) {
  const cum_m = [0];
  for (let k = 1; k < geometry.length; k++) cum_m.push(cum_m[k - 1] + dist(geometry[k - 1], geometry[k]));
  return {
    route_id: 'test', mode: 'car', provider: 'osm', distance_m: cum_m.at(-1), duration_s: cum_m.at(-1) / 10,
    geometry, cum_m, bridges: [], pois: [], dest_side: 'left', warnings: [],
    steps: steps.map((s, i) => ({
      i, at_m: s.at, type: s.type, modifier: s.modifier ?? null, exit: null, lat: 0, lon: 0,
      bearing_before: 0, bearing_after: 0, road_name: '', road_ref: '', landmark: s.landmark ?? null,
      bridge_hint: null, fallback_text: s.fallback ?? `${s.type} ${s.modifier ?? ''}`.trim(),
      text: s.text ?? { prepare: `In 300 metres, turn ${s.modifier}.`, approach: `Turn ${s.modifier} now.`, now: null, continue: null },
    })),
    ...extra,
  };
}

// straight road due north from o, `len` metres, a point every 25 m
export function straight(len, o = [23.0, 72.5]) {
  const pts = [];
  for (let m = 0; m <= len; m += 25) pts.push(offset(o, 0, m));
  return pts;
}

export { dist, offset, bearing };

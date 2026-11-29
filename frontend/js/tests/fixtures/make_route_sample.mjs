// builds route_sample.json from the recorded ola driving response: node frontend/js/tests/fixtures/make_route_sample.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { dist, offset } from '../../nav/progress.js';

const here = new URL('.', import.meta.url);
const ola = JSON.parse(readFileSync(new URL('../../../../backend/tests/fixtures/ola_directions_driving.json', here)));

function decode(str) {
  const pts = [];
  let i = 0, lat = 0, lon = 0;
  const next = () => {
    let b, shift = 0, out = 0;
    do { b = str.charCodeAt(i++) - 63; out |= (b & 0x1f) << shift; shift += 5; } while (b >= 0x20);
    return out & 1 ? ~(out >> 1) : out >> 1;
  };
  while (i < str.length) { lat += next(); lon += next(); pts.push([lat / 1e5, lon / 1e5]); }
  return pts;
}

const r = ola.routes[0], leg = r.legs[0];
const geometry = decode(r.overview_polyline);
const cum_m = [0];
for (let k = 1; k < geometry.length; k++) cum_m.push(+(cum_m[k - 1] + dist(geometry[k - 1], geometry[k])).toFixed(1));

const nearestIdx = (p) => geometry.reduce((b, g, k) => (dist(g, p) < dist(geometry[b], p) ? k : b), 0);
const MAN = {
  depart: ['depart', null], arrive: ['arrive', null], continue: ['continue', 'straight'], 'u-turn': ['uturn', 'uturn'],
  'turn-left': ['turn', 'left'], 'turn-right': ['turn', 'right'],
  'turn-slight-left': ['turn', 'slight left'], 'turn-slight-right': ['turn', 'slight right'],
};
const VERB = {
  left: 'turn left', right: 'turn right', 'slight left': 'keep slightly left',
  'slight right': 'keep slightly right', uturn: 'make a U-turn when safe',
};
const words = (m) => (m < 100 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 50) * 50);
const cap = (s) => s[0].toUpperCase() + s.slice(1);

// mimic routing.py cleanup: name-change "continue" steps carry no turn, so drop them
const raw = leg.steps.filter((s) => s.maneuver !== 'continue');
let prevAt = 0;
const steps = raw.map((s, i) => {
  const [type, modifier] = MAN[s.maneuver] || ['turn', null];
  const at_m = cum_m[nearestIdx([s.start_location.lat, s.start_location.lng])];
  const road = (s.instructions.match(/onto (.+)$/) || [])[1] || '';
  const verb = VERB[modifier] || 'continue';
  const onto = road ? ` onto ${road}` : '';
  const leg_m = at_m - prevAt;
  prevAt = at_m;
  let prepare = `In ${words(Math.min(leg_m, 800))} metres, ${verb}${onto}.`;
  let approach = modifier === 'uturn' ? 'Make a U-turn now, when safe.' : `${cap(verb)} now${onto}.`;
  if (type === 'depart') { prepare = `Head out${onto || ' on Thaltej Road'}.`; approach = prepare; }
  if (type === 'arrive') { prepare = `In ${words(leg_m)} metres, your destination is on the right.`; approach = 'You have arrived. Your destination is on the right.'; }
  return {
    i, at_m, type, modifier, exit: null, lat: s.start_location.lat, lon: s.start_location.lng,
    bearing_before: s.bearing_before, bearing_after: s.bearing_after,
    road_name: road, road_ref: '', landmark: null, bridge_hint: null,
    fallback_text: s.instructions,
    text: { prepare, approach, now: null, continue: null },
  };
});

// a landmark on the first left turn, petrol pump just before it on the right
const t1 = steps[1];
const lm = offset(offset([t1.lat, t1.lon], (t1.bearing_before + 180) % 360, 30), (t1.bearing_before + 90) % 360, 12);
t1.landmark = { name: 'HP petrol pump', kind: 'fuel', lat: +lm[0].toFixed(6), lon: +lm[1].toFixed(6), side: 'right', position: 'before', dist_m: 32 };
t1.text.prepare = `In ${words(t1.at_m)} metres, turn left after the HP petrol pump on your right.`;
t1.text.approach = 'Turn left now, just after the petrol pump.';

// long legs get a calm "carry on" line
steps.forEach((s, k) => {
  const nxt = steps[k + 1];
  if (nxt && nxt.at_m - s.at_m > 1000 && s.type !== 'depart') s.text.continue = `Continue straight for ${((nxt.at_m - s.at_m) / 1000).toFixed(1)} km.`;
});

// the route climbs shivranjani flyover right after the 132 ft ring road turn
const flyStart = leg.steps.find((s) => /Flyover/.test(s.instructions));
const flyEnd = leg.steps[leg.steps.indexOf(flyStart) + 1];
const start_m = cum_m[nearestIdx([flyStart.start_location.lat, flyStart.start_location.lng])];
const end_m = cum_m[nearestIdx([flyEnd.start_location.lat, flyEnd.start_location.lng])];
const hinted = steps.findLast((s) => s.at_m <= start_m && start_m - s.at_m <= 300);
if (hinted) {
  hinted.bridge_hint = 'up';
  hinted.text.prepare = hinted.text.prepare.replace(/\.$/, ', then go up the flyover.');
}

const route = {
  route_id: 'fixture-thaltej-shivranjani', mode: 'car', provider: 'ola',
  distance_m: leg.distance, duration_s: leg.duration,
  geometry, cum_m, steps,
  bridges: [{ start_m, end_m, name: 'Shivranjani Flyover', relation: 'on_route' }],
  pois: [{ name: 'HP petrol pump', kind: 'fuel', lat: t1.landmark.lat, lon: t1.landmark.lon, at_m: t1.at_m - 30, offset_m: 12, side: 'right' }],
  dest_side: 'right', warnings: [],
};
writeFileSync(new URL('route_sample.json', here), JSON.stringify(route, null, 1) + '\n');
console.log(`route_sample.json: ${geometry.length} pts, ${steps.length} steps, ${cum_m.at(-1)} m`);

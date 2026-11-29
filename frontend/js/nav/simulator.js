// Replays route geometry: ?sim=1&speed=30&noise=5&scenario=normal|wrongturn|gpsdrop|netdrop (PLAN.md §7.4). Owner: agent E.
// scenarios can be combined: scenario=wrongturn,netdrop
import { emit, on } from '../bus.js';
import { bearing, offset } from './progress.js';
import * as navigator from './navigator.js';
import * as speaker from '../audio/speaker.js';
import * as i18n from '../i18n.js';
import * as api from '../api.js';
import * as hud from '../ui/hud.js';

let sim = null;

export function params(search = globalThis.location?.search ?? '') {
  const q = new URLSearchParams(search);
  return {
    on: q.get('sim') === '1', fixture: q.get('fixture') === '1',
    speedKmh: Number(q.get('speed')) || 30,
    noiseM: q.has('noise') ? Number(q.get('noise')) || 0 : 5,
    scenario: q.get('scenario') || 'normal',
  };
}

function pointAt(route, m) {
  const g = route.geometry, cum = route.cum_m;
  let k = cum.findIndex((c) => c > m) - 1;
  if (k < 0) k = m <= 0 ? 0 : g.length - 2;
  const f = Math.min(1, Math.max(0, (m - cum[k]) / (cum[k + 1] - cum[k] || 1)));
  return { p: [g[k][0] + f * (g[k + 1][0] - g[k][0]), g[k][1] + f * (g[k + 1][1] - g[k][1])], heading: bearing(g[k], g[k + 1]) };
}

const gauss = () => Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());

let realFetch = null;
const restoreFetch = () => { if (realFetch) globalThis.fetch = realFetch; realFetch = null; };
// a real outage hits every call (route, tts, turn), so patch fetch itself
function netDrop(ms) {
  restoreFetch();
  const before = realFetch = globalThis.fetch;
  globalThis.fetch = () => Promise.reject(new TypeError('sim netdrop'));
  emit('status', { key: 'net', state: 'warn', note: 'sim drop' });
  return setTimeout(() => {
    if (realFetch === before) restoreFetch();
    emit('status', { key: 'net', state: 'ok', note: '' });
  }, ms);
}

export function start(route, { speedKmh = 30, noiseM = 5, scenario = 'normal' } = {}) {
  stop();
  const scen = new Set(String(scenario).split(','));
  // scenarios kick in at step 3 (or the last real turn on short routes)
  const trigger = route.steps[Math.min(3, route.steps.length - 2)];
  const s = sim = { route, m: 0, speedKmh, noiseM, playing: true, off: null, fired: !trigger, dropUntil: 0, netTimer: null };

  s.unsub = on('nav:rerouted', ({ route: next }) => { s.route = next; s.m = 0; s.off = null; });
  s.timer = setInterval(() => s.playing && tick(s, scen, trigger), 1000);
  panel(s, scen);
  return s;
}

function tick(s, scen, trigger) {
  const v = s.speedKmh / 3.6;
  let p, heading, speed = v;
  if (s.off) {
    // missed turn: drive 150 m straight on, then wait there for the reroute
    s.off.m = Math.min(150, s.off.m + v);
    if (s.off.m >= 150) speed = 0;
    p = offset(s.off.from, s.off.brg, s.off.m);
    heading = s.off.brg;
  } else {
    const end = s.route.cum_m.at(-1);
    s.m = Math.min(end, s.m + v);
    if (!s.fired && s.m >= trigger.at_m) {
      s.fired = true;
      s.m = trigger.at_m;
      // the classic mistake: miss the turn and keep going straight
      if (scen.has('wrongturn')) s.off = { from: pointAt(s.route, s.m).p, brg: trigger.bearing_before, m: 0 };
      if (scen.has('gpsdrop')) s.dropUntil = Date.now() + 15000;
      if (scen.has('netdrop')) s.netTimer = netDrop(30000);
    }
    ({ p, heading } = pointAt(s.route, s.m));
    if (s.m >= end) { speed = 0; s.playing = false; }
  }
  if (Date.now() < s.dropUntil) return;
  const n = s.noiseM;
  if (n) p = offset(offset(p, 0, gauss() * n), 90, gauss() * n);
  emit('gps:fix', { lat: p[0], lon: p[1], accuracy_m: Math.max(4, n * 2), speed_mps: speed, heading, t: Date.now() });
}

export function stop() {
  if (!sim) return;
  clearInterval(sim.timer);
  clearTimeout(sim.netTimer);
  restoreFetch();
  sim.unsub();
  sim = null;
}

function panel(s, scen) {
  const el = globalThis.document?.getElementById('sim');
  if (!el) return;
  el.hidden = false;
  const play = el.querySelector('#sim-play'), speed = el.querySelector('#sim-speed'), val = el.querySelector('#sim-speed-val');
  const scnEl = el.querySelector('#sim-scn');
  if (scnEl) scnEl.textContent = [...scen].join(' + ');
  const sync = () => {
    if (play) { play.textContent = s.playing ? 'pause' : 'play'; play.setAttribute('aria-pressed', String(!s.playing)); }
    if (val) val.textContent = `${s.speedKmh} km/h`;
  };
  if (play) play.onclick = () => { s.playing = !s.playing; sync(); };
  if (speed) { speed.value = s.speedKmh; speed.oninput = () => { s.speedKmh = Number(speed.value); sync(); }; }
  sync();
}

// dev hook: ?sim=1&fixture=1 drives the recorded route with no backend routing and no dialog
export async function devFixture() {
  const p = params();
  const route = await fetch('js/tests/fixtures/route_sample.json').then((r) => r.json());
  const end = route.geometry.at(-1);
  hud.wire(navigator.current);
  hud.showRoute(route);
  navigator.startRoute(route, {
    lang: 'en', mode: route.mode, verbosity: 'normal',
    destination: { lat: end[0], lon: end[1], name: 'fixture destination' },
    api,
    t: i18n.t,
    say: (text, o) => {
      console.log(`[say p${o.priority}] ${text}`);
      try { speaker.say(text, o); } catch { /* speaker not merged yet */ }
    },
    prefetch: (text, lang) => { try { speaker.prefetch(text, lang); } catch { /* same */ } },
  });
  return start(route, p);
}

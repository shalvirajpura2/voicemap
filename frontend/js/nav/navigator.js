// fix -> progress -> announcer -> speaker; off-route, wrong-way, reroute, arrival (PLAN.md §7.3). Owner: agent E.
// ctx: { say(text, {lang, priority}), t(key, lang, vars), api: {route}, prefetch(text, lang),
//        lang, mode, verbosity, destination: {lat, lon, name}, now() }. ctx is read live, so the caller may mutate lang/verbosity.
import { on, emit } from '../bus.js';
import { snap } from './progress.js';
import { decide } from './announcer.js';

const P = { URGENT: 3, NORMAL: 2, LOW: 1 };
const RETRY_MS = 15000, DEBOUNCE_MS = 10000, LOST_MS = 10000;
// used only when i18n is missing or throws, so the trip never goes silent
const EN = {
  rerouting: 'Finding a new route.',
  wrong_way: 'You seem to be going the wrong way. Make a U-turn when safe.',
  gps_weak: 'GPS is weak right now, please follow the road signs.',
  net_down: "I'll find a new route once the network is back.",
  arrived: 'You have arrived.',
};

let nav = null;

export function startRoute(route, ctx = {}) {
  stop();
  const now = ctx.now || Date.now;
  const lang = () => ctx.lang || 'en';
  const mode = () => ctx.mode || route.mode || 'car';
  const s = {
    route, progress: null, announced: new Set(), offCount: 0, offEmitted: false,
    lastReroute: -Infinity, rerouting: false, retryTimer: null, netDownSaid: false,
    weakSaid: false, wrongSaidAt: -Infinity, trail: [], lastFixAt: now(), lost: false, arrived: false,
  };
  nav = s;

  const say = (text, priority) => {
    if (!text) return;
    try { if (ctx.say) return ctx.say(text, { lang: lang(), priority }); } catch (e) { console.warn('say failed', e); }
    console.log(`[say p${priority}] ${text}`);
  };
  const phrase = (key, vars = {}) => {
    try { const out = ctx.t?.(key, lang(), vars); if (out) return out; } catch { /* i18n not ready */ }
    return EN[key];
  };
  const prefetch = (text) => { try { if (text) ctx.prefetch?.(text, lang()); } catch { /* best effort */ } };
  const offLimit = (p) => Math.max(35, 1.5 * (p.accuracy_m || 0));
  const status = (key, state, note) => emit('status', { key, state, note });

  function swap(next) {
    Object.assign(s, { route: next, progress: null, announced: new Set(), offCount: 0, offEmitted: false, trail: [] });
    emit('nav:rerouted', { route: next });
  }

  async function reroute(force = false) {
    // a pending retry owns the next attempt, so don't double up
    if (s !== nav || s.rerouting || (!force && (s.retryTimer || now() - s.lastReroute < DEBOUNCE_MS))) return;
    s.rerouting = true;
    s.lastReroute = now();
    if (!force) say(phrase('rerouting'), P.NORMAL);
    const p = s.progress, end = s.route.geometry.at(-1);
    try {
      const next = await ctx.api.route({
        origin: { lat: p.lat, lon: p.lon }, heading: p.heading,
        destination: ctx.destination || { lat: end[0], lon: end[1], name: '' },
        mode: mode(), lang: lang(),
      });
      if (s !== nav) return;
      if (s.netDownSaid) status('net', 'ok', '');
      s.netDownSaid = false;
      swap(next);
    } catch (e) {
      if (s !== nav) return;
      console.warn('reroute failed', e);
      status('net', 'warn', 'offline');
      if (!s.netDownSaid) say(phrase('net_down'), P.NORMAL);
      s.netDownSaid = true;
      s.retryTimer = setTimeout(() => {
        s.retryTimer = null;
        // back on the old route meanwhile? then there's nothing to fix
        if (s.progress && s.progress.off_m > offLimit(s.progress)) reroute(true);
      }, RETRY_MS);
    } finally {
      s.rerouting = false;
    }
  }

  function arrive() {
    s.arrived = true;
    const last = s.route.steps.findLast((x) => x.type === 'arrive');
    // backend renders the arrive step with dest_side already
    say(last?.text.now || last?.text.approach || phrase('arrived', { side: s.route.dest_side }), P.URGENT);
    emit('nav:arrived', {});
    cleanup();
  }

  function onFix(fix) {
    if (s.arrived) return;
    s.lastFixAt = now();
    s.lost = false;
    const p = s.progress = snap(fix, s.route, s.progress);
    emit('nav:progress', p);

    if (p.accuracy_m > 50) {
      status('gps', 'warn', `${Math.round(p.accuracy_m)} m`);
      if (!s.weakSaid) say(phrase('gps_weak'), P.LOW);
      s.weakSaid = true;
    } else {
      status('gps', 'ok', p.accuracy_m == null ? '' : `${Math.round(p.accuracy_m)} m`);
    }

    const off = p.off_m > offLimit(p);
    if (!off) { s.offCount = 0; s.offEmitted = false; }
    else if ((p.speed_mps ?? 0) > 1) s.offCount++;
    if (s.offCount >= 3) {
      if (!s.offEmitted) emit('nav:offroute', { off_m: p.off_m });
      s.offEmitted = true;
      reroute();
    }
    if (off) return; // old route's lines would be wrong now

    const remaining = s.route.cum_m.at(-1) - p.at_m;
    if (remaining < (mode() === 'foot' ? 10 : 25)) return arrive();

    s.trail.push({ t: p.t, at: p.at_m });
    while (s.trail.length && s.trail[0].t < p.t - 6000) s.trail.shift();
    if (s.trail[0].at - p.at_m > 30 && now() - s.wrongSaidAt > 30000) {
      s.wrongSaidAt = now();
      say(phrase('wrong_way'), P.URGENT);
    }

    const lines = decide(p, s.route, { mode: mode(), verbosity: ctx.verbosity || 'normal', announced: s.announced, lang: lang() });
    for (const a of lines) {
      s.announced.add(a.key);
      say(a.text, a.priority);
      const [k, stage] = a.key.split(':');
      if (stage === 'prepare') {
        prefetch(s.route.steps[+k]?.text.approach);
        prefetch(s.route.steps[+k + 1]?.text.prepare);
      }
    }
  }

  const unsub = on('gps:fix', onFix);
  const lostTimer = setInterval(() => {
    if (!s.lost && now() - s.lastFixAt > LOST_MS) {
      s.lost = true;
      status('gps', 'warn', 'lost');
    }
  }, 2000);
  function cleanup() {
    unsub();
    clearInterval(lostTimer);
    clearTimeout(s.retryTimer);
  }
  s.cleanup = cleanup;

  const first = route.steps[1];
  prefetch(first?.text.prepare);
  prefetch(first?.text.approach);
}

export function stop() {
  nav?.cleanup();
  nav = null;
}

export function current() {
  return { route: nav?.route ?? null, progress: nav?.progress ?? null };
}

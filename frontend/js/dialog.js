// phase state machine: IDLE -> AWAITING_CONFIRM -> NAVIGATING -> ARRIVED (PLAN.md §6)
import * as api from './api.js';
import { emit, on } from './bus.js';
import * as earcons from './audio/earcons.js';
import * as listener from './audio/listener.js';
import * as speaker from './audio/speaker.js';
import { t } from './i18n.js';
import * as navigator from './nav/navigator.js';
import * as sim from './nav/simulator.js';
import * as hud from './ui/hud.js';

// sim has no real gps before a route exists, so start trips from thaltej cross roads
const SIM_ORIGIN = { lat: 23.0497, lon: 72.5117 };

const s = { phase: 'IDLE', candidates: null, lastFix: null, navCtx: null, settings: null, busy: false };

export const phase = () => s.phase;

function setPhase(p) {
  s.phase = p;
  emit('phase', { phase: p });
}

function say(text, lang, priority = speaker.PRIORITY.NORMAL) {
  if (!text) return;
  if (s.phase !== 'NAVIGATING') hud.instruction(text, '', '💬');
  speaker.say(text, { lang: lang || s.settings.lang, priority });
}

export function init(settings) {
  s.settings = settings;
  on('gps:fix', (f) => { s.lastFix = f; });
  on('gate:accepted', ({ text, lang, forced }) => handle(text, lang, forced));
  on('nav:arrived', () => {
    setPhase('ARRIVED');
    setTimeout(() => { if (s.phase === 'ARRIVED') setPhase('IDLE'); }, 20000);
  });
  on('settings', (next) => {
    if (s.navCtx) { s.navCtx.lang = next.lang; s.navCtx.mode = next.mode; }
  });
}

export function greet() {
  const lang = s.settings.lang;
  say(`${t('greet', lang)} ${t('where_to', lang)}`, lang);
}

async function handle(text, lang, forced) {
  if (!text) return; // bare "chiku": gate already opened the follow-up window
  if (s.busy) return;
  s.busy = true;
  hud.chiku('thinking');
  const slow = setTimeout(() => earcons.thinking(true), 1200);
  let resp;
  try {
    const cur = navigator.current?.();
    const pos = s.lastFix || (sim.params().on ? SIM_ORIGIN : null);
    resp = await api.turn({
      text, lang, phase: s.phase, forced,
      route_id: cur?.route?.route_id || null,
      progress: cur?.progress || null,
      candidates: s.candidates,
      position: pos ? { lat: pos.lat, lon: pos.lon } : null,
      settings_lang: s.settings.lang,
      last_app_lines: speaker.recentSpoken().slice(0, 2),
    });
  } catch (e) {
    console.warn('turn failed', e);
    speaker.unduck();
    if (s.phase !== 'NAVIGATING') { earcons.error(); say(t('didnt_catch', lang), lang); }
    return;
  } finally {
    clearTimeout(slow);
    earcons.thinking(false);
    s.busy = false;
    hud.chiku('listening');
  }

  const actions = resp.actions || [];
  if (!resp.reply && !actions.length) { speaker.unduck(); return; } // not for chiku, stay quiet

  speaker.stop(); // cuts chiku's current normal line, never a turn instruction
  earcons.ding();
  if (resp.reply) say(resp.reply.text, resp.reply.lang);
  for (const a of actions) await act(a, resp.reply?.lang || lang);
}

async function act(a, lang) {
  switch (a.type) {
    case 'set_candidates':
      s.candidates = a.candidates.length ? a.candidates : null;
      s.convLang = lang; // "haa" alone can't tell us the language, the ask can
      if (s.phase !== 'NAVIGATING') setPhase(s.candidates ? 'AWAITING_CONFIRM' : 'IDLE');
      break;
    case 'start_route':
      // talk back in the language the rider just used, not whatever settings said
      lang = s.convLang || lang;
      if (lang && lang !== s.settings.lang) {
        s.settings.lang = lang;
        listener.setLang(lang);
        emit('settings', s.settings);
      }
      await startRoute(a.destination, lang);
      break;
    case 'stop_route':
      navigator.stop();
      sim.stop();
      speaker.stop({ force: true });
      s.navCtx = null;
      setPhase('IDLE');
      break;
    case 'set_lang':
      s.settings.lang = a.lang;
      listener.setLang(a.lang);
      emit('settings', s.settings);
      await relang(a.lang);
      break;
    case 'set_verbosity':
      if (s.navCtx) s.navCtx.verbosity = a.level;
      break;
    case 'repeat_last': {
      const last = speaker.recentSpoken()[0];
      if (last) speaker.say(last, { lang, priority: speaker.PRIORITY.NORMAL });
      break;
    }
  }
}

async function startRoute(dest, lang) {
  const pos = s.lastFix || (sim.params().on ? SIM_ORIGIN : null);
  if (!pos) { say(t('gps_weak', lang), lang); return; }
  let route;
  try {
    route = await api.route({
      origin: { lat: pos.lat, lon: pos.lon }, heading: s.lastFix?.heading ?? null,
      destination: dest, mode: s.settings.mode, lang: s.settings.lang,
    });
  } catch (e) {
    console.warn('route failed', e);
    say(t('net_down', lang), lang);
    return;
  }
  s.candidates = null;
  s.navCtx = {
    lang: s.settings.lang, mode: s.settings.mode, verbosity: 'normal', destination: dest,
    api, t, say: speaker.say, prefetch: speaker.prefetch,
  };
  setPhase('NAVIGATING');
  hud.showRoute(route);
  navigator.startRoute(route, s.navCtx);
  const first = route.steps[0]?.text?.prepare;
  if (first) speaker.say(first, { lang: s.settings.lang, priority: speaker.PRIORITY.NORMAL });
  const p = sim.params();
  if (p.on) sim.start(route, p);
}

async function relang(lang) {
  const cur = navigator.current?.();
  if (!cur?.route) return;
  try {
    const { steps } = await api.routeText(cur.route.route_id, lang);
    for (const { i, text } of steps) {
      const st = cur.route.steps.find((x) => x.i === i);
      if (st) st.text = text;
    }
  } catch (e) { console.warn('relang failed', e); }
}

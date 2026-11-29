// Instruction card, chiku presence, status chips (PLAN.md §7.5).
import { on } from '../bus.js';
import * as map from './map.js';
import { icon, has } from './icons.js';

const LABEL = { mic: 'mic', gps: 'gps', stt: 'speech', tts: 'voice', llm: 'brain', maps: 'map', net: 'net' };
// legacy glyphs other modules still pass to instruction()
const GLYPH = { '↑': 'straight', '◎': 'arrive', '↻': 'reroute', '💬': 'chiku' };
const SAYS = { off: 'resting', listening: 'listening', heard: 'heard you', thinking: 'thinking', speaking: 'speaking' };

const $ = (id) => globalThis.document?.getElementById(id);

// pick the right font/lang for whatever script the text is in
export function scriptLang(text = '') {
  if (/[઀-૿]/.test(text)) return 'gu';
  if (/[ऀ-ॿ]/.test(text)) return 'hi';
  return 'en';
}

function chip(key) {
  let el = globalThis.document?.querySelector(`.chip[data-key="${key}"]`);
  if (!el && globalThis.document) {
    el = document.createElement('span');
    el.className = 'chip';
    el.dataset.key = key;
    $('chips')?.append(el);
  }
  return el;
}

export function status(key, state, note = '') {
  if (key === 'chiku') return chiku(state);
  const el = chip(key);
  if (!el) return;
  el.className = `chip ${state}`;
  el.textContent = `${LABEL[key] ?? key} ${note}`.trim().toLowerCase();
  el.setAttribute('aria-label', `${LABEL[key] ?? key} ${state} ${note}`.trim());
}

// off | listening | heard | thinking | speaking
export function chiku(state) {
  const el = $('presence');
  if (!el) return;
  el.dataset.state = state;
  const s = $('presence-state');
  if (s) s.textContent = SAYS[state] ?? state;
  el.setAttribute('aria-label', `chiku ${SAYS[state] ?? state}`);
}

const fmt = (m) => (m < 1000 ? `${m < 100 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 50) * 50} m` : `${(m / 1000).toFixed(1)} km`);
export const fmtDist = fmt;

// arrow: maneuver key from arrowFor(), or one of the old glyphs. dist: metres, shown big (not aria-live)
export function instruction(text, sub = '', arrow = 'straight', dist = null) {
  setText('instruction', text);
  setText('sub', sub);
  const key = GLYPH[arrow] ?? (has(arrow) ? arrow : 'straight');
  const a = $('arrow');
  if (a && a.dataset.key !== key) { a.dataset.key = key; a.innerHTML = icon(key); }
  const d = $('dist');
  if (d) {
    const [num, unit] = dist == null ? ['', ''] : fmt(dist).split(' ');
    d.hidden = dist == null;
    if (d.dataset.v !== num + unit) { d.dataset.v = num + unit; d.innerHTML = `<span class="num">${num}</span><span class="unit">${unit}</span>`; }
  }
  const card = $('card');
  if (card) card.dataset.kind = key === 'chiku' ? 'chat' : 'nav';
}

// only touch the dom when the text changes, the instruction is aria-live
function setText(id, text) {
  const el = $(id);
  if (!el || el.textContent === text) return;
  el.textContent = text;
  el.lang = scriptLang(text);
}

export function arrowFor(step) {
  if (!step) return 'straight';
  if (step.type === 'arrive') return 'arrive';
  if (step.type === 'roundabout' || step.type === 'rotary') return 'roundabout';
  if (step.type === 'uturn' || step.modifier === 'uturn') return 'uturn';
  return has(step.modifier) ? step.modifier : 'straight';
}

const textFor = (step) => step.fallback_text || step.text.approach;
// skip the road name when the instruction already says it
const subFor = (step) => [step.landmark?.name, textFor(step).includes(step.road_name) ? '' : step.road_name].filter(Boolean).join(' · ');

export function showProgress(p, route) {
  const step = route?.steps[p.step_i];
  if (!step) return;
  instruction(textFor(step), subFor(step), arrowFor(step), Math.max(0, step.at_m - p.at_m));
}

export function showRoute(route) {
  map.setRoute(route.geometry);
  map.setPins(route.steps.map((s) => s.landmark).filter(Boolean));
  map.follow(true);
  const first = route.steps[1];
  if (first) instruction(textFor(first), subFor(first), arrowFor(first), first.at_m);
}

function caption(text = '', lang) {
  const el = $('caption');
  if (!el) return;
  el.textContent = text;
  el.lang = lang || scriptLang(text);
  el.hidden = !text;
}

// one-time wiring of nav + lead events to card + map; `current` is navigator.current
let wired = false;
export function wire(current) {
  if (wired) return;
  wired = true;
  if (!$('arrow')?.dataset.key) instruction($('instruction')?.textContent ?? '', '', 'chiku');
  on('nav:progress', (p) => {
    map.setUser(p.lat, p.lon, p.heading);
    if (p.off_m > 50) instruction('off route, finding a new way…', '', 'reroute');
    else showProgress(p, current().route);
  });
  on('nav:rerouted', ({ route }) => showRoute(route));
  on('nav:arrived', () => instruction('you have arrived', '', 'arrive'));
  on('chiku', ({ state }) => chiku(state));
  on('said', ({ text, lang }) => caption(text, lang));
  on('voice', ({ muted }) => globalThis.document?.body.classList.toggle('silent', !!muted));
  on('phase', ({ phase }) => {
    if (globalThis.document) document.body.dataset.phase = phase;
    if (phase === 'IDLE') caption('');
  });
}

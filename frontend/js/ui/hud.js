// Instruction card + status chips (PLAN.md §7.5). Owner: agent E.
import { on } from '../bus.js';
import * as map from './map.js';

const LABEL = { chiku: 'chiku', mic: '🎙', gps: 'gps', stt: 'stt', tts: 'tts', llm: 'llm', maps: 'map', net: 'net' };
const ARROW = {
  left: '←', right: '→', 'slight left': '↖', 'slight right': '↗', 'sharp left': '↙', 'sharp right': '↘',
  straight: '↑', uturn: '↶',
};

function chip(key) {
  let el = document.querySelector(`.chip[data-key="${key}"]`);
  if (!el) {
    el = document.createElement('span');
    el.className = 'chip';
    el.dataset.key = key;
    const box = document.getElementById('chips');
    if (key === 'chiku') box?.prepend(el); else box?.append(el);
  }
  return el;
}

export function status(key, state, note = '') {
  const el = chip(key);
  el.className = `chip ${state}`;
  el.textContent = `${LABEL[key] ?? key} ${note}`.trim();
  el.setAttribute('aria-label', `${key} ${state} ${note}`.trim());
}

// listening | heard | thinking | off
export function chiku(state) {
  const el = chip('chiku');
  el.className = `chip chiku ${state}`;
  el.textContent = state === 'off' ? 'chiku' : `chiku · ${state}`;
  el.setAttribute('aria-label', `chiku ${state}`);
}

export function instruction(text, sub = '', arrow = '↑') {
  setText('instruction', text);
  setText('sub', sub);
  setText('arrow', arrow);
}

// only touch the dom when the text changes, the card is aria-live
function setText(id, text) {
  const el = document.getElementById(id);
  if (el && el.textContent !== text) el.textContent = text;
}

export function arrowFor(step) {
  if (!step) return '↑';
  if (step.type === 'arrive') return '◎';
  if (step.type === 'roundabout' || step.type === 'rotary') return '↻';
  if (step.type === 'uturn') return '↶';
  return ARROW[step.modifier] || '↑';
}

const fmt = (m) => (m < 1000 ? `${m < 100 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 50) * 50} m` : `${(m / 1000).toFixed(1)} km`);

export function showProgress(p, route) {
  const step = route?.steps[p.step_i];
  if (!step) return;
  const d = Math.max(0, step.at_m - p.at_m);
  const sub = [fmt(d), step.landmark?.name, step.road_name].filter(Boolean).join(' · ');
  instruction(step.fallback_text || step.text.approach, sub, arrowFor(step));
}

export function showRoute(route) {
  map.setRoute(route.geometry);
  map.setPins(route.steps.map((s) => s.landmark).filter(Boolean));
  map.follow(true);
  const first = route.steps[1];
  if (first) instruction(first.fallback_text || first.text.approach, fmt(first.at_m), arrowFor(first));
}

// one-time wiring of nav events to card + map; `current` is navigator.current
let wired = false;
export function wire(current) {
  if (wired) return;
  wired = true;
  on('nav:progress', (p) => {
    map.setUser(p.lat, p.lon, p.heading);
    if (p.off_m > 50) instruction('off route, finding a new way…', '', '↻');
    else showProgress(p, current().route);
  });
  on('nav:rerouted', ({ route }) => showRoute(route));
  on('nav:arrived', () => instruction('you have arrived', '', '◎'));
}

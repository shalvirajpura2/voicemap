// trip panel while navigating: from -> to, distance left, arrival time, end trip
import { emit, on } from '../bus.js';
import * as navigator from '../nav/navigator.js';
import * as map from './map.js';
import { icon } from './icons.js';
import { fmtDist, scriptLang } from './hud.js';

export const arriveAt = (ms) => new Date(ms).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }).toLowerCase();
const mins = (s) => (s < 60 ? 'under a min' : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`);

let _init = false;
export function init() {
  if (_init) return;
  _init = true;
  const $ = (id) => document.getElementById(id);
  const el = $('trip'), end = $('trip-end');
  let phase = null, armed = null;
  end.innerHTML = `${icon('end')}<span>end trip</span>`;

  const text = (id, t) => { const n = $(id); if (n.textContent !== t) { n.textContent = t; n.lang = scriptLang(t); } };
  // phase null = no dialog driving us (the sim fixture), so trust nav progress
  const show = (on) => { el.hidden = !on; };
  const disarm = () => { clearTimeout(armed); armed = null; end.classList.remove('armed'); end.querySelector('span').textContent = 'end trip'; };

  const left = (m, s) => {
    text('trip-left', fmtDist(m));
    text('trip-time', mins(s));
    text('trip-eta', `arrive ${arriveAt(Date.now() + s * 1000)}`);
  };
  on('trip', ({ from, to, distance_m: m, duration_s: s }) => {
    if (m != null && s != null) left(m, s);
    text('trip-from', from?.name || 'your location');
    text('trip-to', to?.name || 'destination');
    map.setEndpoints(from, to);
  });
  on('phase', ({ phase: p }) => { phase = p; show(p === 'NAVIGATING'); if (p !== 'NAVIGATING') disarm(); });
  on('nav:progress', (p) => {
    if (phase == null) show(true);
    const { route } = navigator.current();
    if (!route) return;
    const m = Math.max(0, route.cum_m.at(-1) - p.at_m);
    left(m, m / (route.distance_m / (route.duration_s || 1)));
  });
  // two taps, no browser confirm(): first arms, second ends
  end.onclick = () => {
    if (!armed) {
      end.classList.add('armed');
      end.querySelector('span').textContent = 'tap again to end';
      armed = setTimeout(disarm, 4000);
      return;
    }
    disarm();
    emit('ui:cancel', {});
  };
}

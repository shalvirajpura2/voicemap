// anonymous usage counts for umami. only choices and counts, never where someone is or what they said.
import { on } from './bus.js';

const track = (name, data) => globalThis.umami?.track(name, data);

export function load(id, src = 'https://cloud.umami.is/script.js') {
  const s = document.createElement('script');
  s.defer = true;
  s.src = src;
  s.dataset.websiteId = id;
  s.dataset.doNotTrack = 'true'; // respect the browser's do-not-track setting
  document.head.append(s);
}

export function wire(getSettings) {
  const base = () => ({ lang: getSettings().lang, mode: getSettings().mode });
  let phase = 'IDLE';
  let lang = null;
  on('app:start', () => { lang = getSettings().lang; track('start', base()); });
  on('phase', ({ phase: next }) => {
    if (next === 'NAVIGATING' && phase !== 'NAVIGATING') track('trip_start', base());
    if (phase === 'NAVIGATING' && next === 'IDLE') track('trip_end_early', base());
    phase = next;
  });
  on('nav:arrived', () => track('arrived', base()));
  on('nav:rerouted', () => track('reroute', base()));
  on('turn', ({ intent, lang: l }) => { if (intent !== 'not_for_me') track('ask', { intent, lang: l }); });
  on('voice', ({ muted }) => track(muted ? 'chiku_muted' : 'chiku_unmuted'));
  on('mic', ({ muted }) => { if (muted) track('mic_off'); });
  on('settings', (s) => {
    if (lang && s.lang !== lang) track('language', { lang: s.lang });
    lang = s.lang;
  });
}

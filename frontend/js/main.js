// boot: one start tap -> unlock audio, mic, gps, wake lock -> chiku greets
import * as analytics from './analytics.js';
import * as api from './api.js';
import { emit, on } from './bus.js';
import * as gate from './audio/gate.js';
import * as listener from './audio/listener.js';
import * as speaker from './audio/speaker.js';
import * as dialog from './dialog.js';
import { t } from './i18n.js';
import * as gps from './nav/gps.js';
import * as navigator from './nav/navigator.js';
import * as sim from './nav/simulator.js';
import * as controls from './ui/controls.js';
import * as hud from './ui/hud.js';
import * as map from './ui/map.js';
import * as search from './ui/search.js';
import * as trip from './ui/trip.js';

const FREE_STYLE = 'https://tiles.openfreemap.org/styles/dark';
const state = { health: null, settings: { lang: 'en', mode: 'car', passengers: false } };
let wakeLock = null;

async function boot() {
  try {
    state.health = await api.health();
  } catch {
    state.health = { maps: 'osm', map_style_url: FREE_STYLE, stt: 'browser', tts: 'browser', missing_keys: [] };
  }
  let style = state.health.map_style_url;
  if (style.startsWith('/') && !(await fetch(style).then((r) => r.ok).catch(() => false))) style = FREE_STYLE;
  map.init(document.getElementById('map'), style, [23.0225, 72.5714]);
  hud.wire(navigator.current);
  search.init();
  controls.init();
  controls.initWelcome();
  trip.init();
  hud.status('maps', state.health.maps === 'ola' ? 'ok' : 'warn', state.health.maps);
  hud.status('stt', state.health.stt === 'browser' ? 'warn' : 'ok', state.health.stt);
  hud.chiku('off');
  dialog.init(state.settings);

  const p = sim.params();
  // simulator runs are us testing, keep them out of the numbers
  if (state.health.umami_id && !p.on) {
    analytics.load(state.health.umami_id);
    analytics.wire(() => state.settings);
  }
  if (p.on && p.fixture) { document.getElementById('start').hidden = true; sim.devFixture(); }
}

async function keepAwake() {
  try { wakeLock = await navigator_wakeLock(); } catch { /* not supported, screen may sleep */ }
}
const navigator_wakeLock = () => globalThis.navigator.wakeLock?.request('screen');
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && wakeLock?.released !== false) keepAwake();
});

document.getElementById('start').addEventListener('click', () => begin(true));

// typing a destination before tapping start counts as the start tap (same gesture unlocks audio)
on('ui:destination', () => { if (!document.getElementById('start').hidden) begin(false); });

async function begin(greet) {
  const btn = document.getElementById('start');
  if (btn.hidden) return;
  btn.hidden = true;
  speaker.unlock();
  keepAwake();
  gate.init({ getPhase: dialog.phase, getSettings: () => state.settings });
  await openMic();
  gps.start();
  emit('app:start', { settings: state.settings });
  if (greet) dialog.greet();
}

const dlg = document.getElementById('settings');
document.getElementById('settings-open').onclick = () => dlg.showModal();
document.getElementById('settings-close').onclick = () => {
  state.settings.lang = document.getElementById('set-lang').value;
  state.settings.mode = document.getElementById('set-mode').value;
  state.settings.passengers = document.getElementById('set-passengers').checked;
  listener.setLang?.(state.settings.lang);
  listener.setPreset?.(state.settings.mode === 'two_wheeler' ? 'bike' : 'normal');
  emit('settings', state.settings);
  dlg.close();
};

let micMuted = false;

async function openMic() {
  try {
    await listener.start({
      lang: state.settings.lang,
      useWebSpeech: state.health.stt === 'browser',
      getPhase: dialog.phase,
      preset: state.settings.mode === 'two_wheeler' ? 'bike' : undefined,
    });
    micMuted = false;
    chiku('listening');
  } catch (err) {
    console.warn('mic failed', err);
    micMuted = true;
    chiku('off');
    speaker.say(t('mic_denied', state.settings.lang), { lang: state.settings.lang });
  }
  emit('mic', { muted: micMuted });
}

// muting the mic really stops listening: nothing leaves the phone while it's off
on('ui:mic', async ({ muted }) => {
  if (muted) {
    listener.stop();
    micMuted = true;
    chiku('off');
    emit('mic', { muted: true });
  } else {
    await openMic();
  }
});

const chiku = (state) => emit('chiku', { state: micMuted && state !== 'speaking' ? 'off' : state });
// start-screen language pills and the settings dialog both land here
on('settings', (next) => {
  if (next === state.settings) return;
  Object.assign(state.settings, next);
  listener.setLang?.(state.settings.lang);
});
on('speech:start', () => chiku('heard'));
on('gate:dropped', () => chiku('listening'));
on('speak:start', () => chiku('speaking'));
on('speak:end', () => chiku('listening'));
on('status', ({ key, state: s, note }) => hud.status(key, s, note));
boot();

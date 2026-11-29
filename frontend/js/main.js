// boot: one start tap -> unlock audio, mic, gps, wake lock -> chiku greets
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
import * as hud from './ui/hud.js';
import * as map from './ui/map.js';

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
  hud.status('maps', state.health.maps === 'ola' ? 'ok' : 'warn', state.health.maps);
  hud.status('stt', state.health.stt === 'browser' ? 'warn' : 'ok', state.health.stt);
  hud.chiku('off');
  dialog.init(state.settings);

  const p = sim.params();
  if (p.on && p.fixture) { document.getElementById('start').hidden = true; sim.devFixture(); }
}

async function keepAwake() {
  try { wakeLock = await navigator_wakeLock(); } catch { /* not supported, screen may sleep */ }
}
const navigator_wakeLock = () => globalThis.navigator.wakeLock?.request('screen');
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && wakeLock?.released !== false) keepAwake();
});

document.getElementById('start').addEventListener('click', async (e) => {
  e.currentTarget.hidden = true;
  speaker.unlock();
  keepAwake();
  gate.init({ getPhase: dialog.phase, getSettings: () => state.settings });
  try {
    await listener.start({
      lang: state.settings.lang,
      useWebSpeech: state.health.stt === 'browser',
      getPhase: dialog.phase,
      preset: state.settings.mode === 'two_wheeler' ? 'bike' : undefined,
    });
    hud.chiku('listening');
  } catch (err) {
    console.warn('mic failed', err);
    hud.chiku('off');
    speaker.say(t('mic_denied', state.settings.lang), { lang: state.settings.lang });
  }
  gps.start();
  emit('app:start', { settings: state.settings });
  dialog.greet();
});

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

on('speech:start', () => hud.chiku('heard'));
on('gate:dropped', () => hud.chiku('listening'));
on('status', ({ key, state: s, note }) => hud.status(key, s, note));
boot();

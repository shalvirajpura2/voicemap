// Boot (lead-owned): Start tap -> unlock audio -> permissions -> wake lock -> wire modules.
import * as api from './api.js';
import { emit, on } from './bus.js';
import * as map from './ui/map.js';
import * as hud from './ui/hud.js';

const state = { health: null, settings: { lang: 'en', mode: 'car', passengers: false } };

async function boot() {
  try {
    state.health = await api.health();
  } catch {
    state.health = { maps: 'osm', map_style_url: 'https://tiles.openfreemap.org/styles/dark', stt: 'browser', missing_keys: [] };
  }
  let style = state.health.map_style_url;
  if (style.startsWith('/') && !(await fetch(style, { method: 'GET' }).then((r) => r.ok).catch(() => false))) {
    style = 'https://tiles.openfreemap.org/styles/dark'; // Ola style unavailable -> free OSM tiles
  }
  map.init(document.getElementById('map'), style, [23.0225, 72.5714]);
  hud.status('maps', state.health.maps === 'ola' ? 'ok' : 'warn', state.health.maps);
  hud.status('stt', state.health.stt === 'browser' ? 'warn' : 'ok', state.health.stt);
}

document.getElementById('start').addEventListener('click', async (e) => {
  e.currentTarget.hidden = true;
  emit('app:start', { settings: state.settings });
  // Phase 2 (lead): speaker.unlock(), listener.start(), gps.start(), wakeLock, dialog.greet()
});

const dlg = document.getElementById('settings');
document.getElementById('settings-open').onclick = () => dlg.showModal();
document.getElementById('settings-close').onclick = () => {
  state.settings.lang = document.getElementById('set-lang').value;
  state.settings.mode = document.getElementById('set-mode').value;
  state.settings.passengers = document.getElementById('set-passengers').checked;
  emit('settings', state.settings);
  dlg.close();
};

on('status', ({ key, state: s, note }) => hud.status(key, s, note));
boot();

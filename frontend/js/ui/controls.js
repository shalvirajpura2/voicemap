// map control rail: zoom, overview, recenter, mic + chiku voice toggles
import { emit, on } from '../bus.js';
import * as map from './map.js';
import { icon } from './icons.js';

const state = { mic: false, voice: false };

function paint(btn, muted, onIcon, offIcon, onLabel, offLabel) {
  btn.innerHTML = icon(muted ? offIcon : onIcon);
  btn.setAttribute('aria-pressed', String(muted));
  btn.setAttribute('aria-label', muted ? offLabel : onLabel);
  btn.title = muted ? offLabel : onLabel;
}

let _init = false;
export function init() {
  if (_init) return;
  _init = true;
  const $ = (id) => document.getElementById(id);
  const mic = $('ctl-mic'), voice = $('ctl-voice'), recenter = $('ctl-recenter');
  const set = {
    mic: (m) => paint(mic, state.mic = !!m, 'mic', 'mic-off', 'mute my mic', 'mic is off, tap to unmute'),
    voice: (m) => paint(voice, state.voice = !!m, 'voice', 'voice-off', 'ride in silence', 'chiku is silent, tap for voice'),
  };
  $('ctl-in').innerHTML = icon('plus');
  $('ctl-out').innerHTML = icon('minus');
  $('ctl-overview').innerHTML = icon('overview');
  recenter.innerHTML = `${icon('locate')}<span>recenter</span>`;
  set.mic(false);
  set.voice(false);

  $('ctl-in').onclick = map.zoomIn;
  $('ctl-out').onclick = map.zoomOut;
  $('ctl-overview').onclick = map.overview;
  recenter.onclick = () => map.follow(true);
  // optimistic flip; the lead's 'mic' / 'voice' events are the truth
  mic.onclick = () => { set.mic(!state.mic); emit('ui:mic', { muted: state.mic }); };
  voice.onclick = () => { set.voice(!state.voice); emit('ui:voice', { muted: state.voice }); };
  on('mic', ({ muted }) => set.mic(muted));
  on('voice', ({ muted }) => set.voice(muted));
  on('map:free', () => { recenter.hidden = false; });
  on('map:follow', () => { recenter.hidden = true; });
}

const WELCOME = {
  en: ['just say where you want to go', 'start', 'rather type? the search bar works too'],
  hi: ['बस बोलिए, कहाँ जाना है', 'शुरू करें', 'टाइप करना है? ऊपर सर्च बार भी है'],
  gu: ['બસ બોલો, ક્યાં જવું છે', 'શરૂ કરો', 'ટાઇપ કરવું છે? ઉપર સર્ચ બાર પણ છે'],
};

// start screen language pills + settings button
let _initWelcome = false;
export function initWelcome() {
  if (_initWelcome) return;
  _initWelcome = true;
  const $ = (id) => document.getElementById(id);
  const sel = $('set-lang');
  const pills = [...document.querySelectorAll('#welcome .lang')];
  const show = (lang) => {
    pills.forEach((p) => p.setAttribute('aria-checked', String(p.dataset.lang === lang)));
    const [line, go, hint] = WELCOME[lang] ?? WELCOME.en;
    for (const [id, t] of [['welcome-line', line], ['start-label', go], ['welcome-hint', hint]]) { $(id).textContent = t; $(id).lang = lang; }
  };
  pills.forEach((p) => p.addEventListener('click', () => {
    sel.value = p.dataset.lang;
    show(sel.value);
    emit('settings', { lang: sel.value, mode: $('set-mode').value, passengers: $('set-passengers').checked });
  }));
  show(sel.value);
  const gear = $('settings-open');
  gear.innerHTML = icon('settings');
  gear.addEventListener('click', () => emit('settings-open', {}));
}

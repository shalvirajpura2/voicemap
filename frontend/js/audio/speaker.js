// Priority queue TTS with duck/unduck/stop, cache, prefetch, speechSynthesis fallback (PLAN.md §1.3). Owner: agent D.
// Emits speak:start {id, text, priority} and speak:end {id, interrupted, priority} (also on interrupt/stop).
import * as api from '../api.js';
import { on, emit } from '../bus.js';

export const PRIORITY = { URGENT: 3, NORMAL: 2, LOW: 1 };
const VOICE_LANG = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };
const CACHE_MAX = 120;

let ctx = null, gain = null;
let queue = [];
let current = null; // {id, text, lang, priority, done, src?, synth?}
let history = []; // last spoken texts, newest last
let ducked = false;
let ttsDown = false; // server said no tts key -> stop asking
let forceBrowser = false;
let seq = 0;
const cache = new Map(); // `${lang}|${text}` -> Promise<AudioBuffer|null>

const hasSynth = () => typeof speechSynthesis !== 'undefined';

function ensureCtx() {
  if (ctx || typeof AudioContext === 'undefined') return ctx;
  ctx = new AudioContext();
  gain = ctx.createGain();
  gain.connect(ctx.destination);
  return ctx;
}

export function audioContext() { return ensureCtx(); }

// call inside the start tap: mobile browsers only allow audio after a gesture
export function unlock() {
  const c = ensureCtx();
  if (c) {
    c.resume();
    const src = c.createBufferSource();
    src.buffer = c.createBuffer(1, 1, 22050);
    src.connect(c.destination);
    src.start(0);
  }
  if (hasSynth()) {
    const u = new SpeechSynthesisUtterance(' ');
    u.volume = 0;
    speechSynthesis.speak(u);
  }
}

// testing aid: skip /api/tts and always use speechSynthesis
export function setForceBrowser(v) { forceBrowser = !!v; }

function fetchAudio(text, lang) {
  const key = `${lang}|${text}`;
  if (cache.has(key)) {
    const p = cache.get(key);
    cache.delete(key); cache.set(key, p); // lru touch
    return p;
  }
  if (ttsDown || forceBrowser || !ensureCtx()) return Promise.resolve(null);
  const p = api.tts(text, lang)
    .then((blob) => blob.arrayBuffer())
    .then((buf) => ctx.decodeAudioData(buf))
    .catch((e) => {
      if (e?.status === 501 || e?.status === 503) ttsDown = true;
      cache.delete(key); // don't cache failures, the network may come back
      emit('status', { key: 'tts', state: 'warn', note: 'browser' });
      return null;
    });
  cache.set(key, p);
  if (cache.size > CACHE_MAX) cache.delete(cache.keys().next().value);
  return p;
}

export function prefetch(text, lang) { if (text) fetchAudio(text, lang || 'en'); }

let muted = false;
// ride in silence: lines still reach the screen as captions, nothing plays
export function setMuted(v) {
  muted = !!v;
  if (muted) stop({ force: true });
}
export const isMuted = () => muted;

/** @returns {string} id */
export function say(text, { lang = 'en', priority = PRIORITY.NORMAL } = {}) {
  emit('said', { text, lang });
  const item = { id: `s${++seq}`, text, lang, priority, done: false };
  if (muted) return item.id;
  // stable insert: after everything with >= priority
  const at = queue.findIndex((q) => q.priority < priority);
  at === -1 ? queue.push(item) : queue.splice(at, 0, item);
  if (current && priority === PRIORITY.URGENT && current.priority < PRIORITY.URGENT) {
    finish(current, true); // stale answer is dropped, not resumed
  } else if (!current) {
    playNext();
  }
  return item.id;
}

async function playNext() {
  if (current || !queue.length) return;
  const item = current = queue.shift();
  const buf = await fetchAudio(item.text, item.lang);
  if (item.done) return; // interrupted while fetching
  emit('speak:start', { id: item.id, text: item.text, priority: item.priority });
  if (buf) playBuffer(item, buf);
  else playSynth(item);
}

function playBuffer(item, buf) {
  if (ctx.state === 'suspended') ctx.resume();
  gain.gain.cancelScheduledValues(ctx.currentTime);
  gain.gain.setValueAtTime(ducked ? gain.gain.value : 1, ctx.currentTime);
  const src = ctx.createBufferSource();
  src.buffer = buf;
  src.connect(gain);
  src.onended = () => finish(item, false);
  item.src = src;
  src.start();
}

function pickVoice(tag) {
  const voices = speechSynthesis.getVoices();
  const norm = (l) => l.replace('_', '-').toLowerCase();
  return voices.find((v) => norm(v.lang) === tag.toLowerCase())
    || voices.find((v) => norm(v.lang).startsWith(tag.slice(0, 2)));
}

function playSynth(item) {
  if (!hasSynth()) { finish(item, false); return; }
  const tag = VOICE_LANG[item.lang] || item.lang;
  const u = new SpeechSynthesisUtterance(item.text);
  u.lang = tag;
  const v = pickVoice(tag);
  if (v) u.voice = v;
  u.onend = u.onerror = () => finish(item, false);
  item.synth = u;
  if (speechSynthesis.paused && !ducked) speechSynthesis.resume(); // chrome keeps pause across cancel
  speechSynthesis.speak(u);
  if (ducked) speechSynthesis.pause();
}

function finish(item, interrupted) {
  if (!item || item.done) return;
  item.done = true;
  if (item.src) { item.src.onended = null; try { item.src.stop(); } catch {} }
  if (item.synth) { item.synth.onend = item.synth.onerror = null; if (interrupted) speechSynthesis.cancel(); }
  history = [...history, item.text].slice(-2);
  if (current === item) current = null;
  if (!current && !queue.length) ducked = false;
  emit('speak:end', { id: item.id, interrupted, priority: item.priority });
  playNext();
}

export function duck(level = 0.2) {
  ducked = true;
  if (current?.src) gain.gain.setTargetAtTime(level, ctx.currentTime, 0.015); // ~45 ms to 95%
  else if (current?.synth) speechSynthesis.pause(); // no live volume on speechSynthesis
}

export function unduck() {
  if (!ducked) return;
  ducked = false;
  if (gain) gain.gain.setTargetAtTime(1, ctx.currentTime, 0.03);
  if (hasSynth() && speechSynthesis.paused) speechSynthesis.resume();
}

// barge-in stop. URGENT turn lines are never skipped (§1.2b): a playing URGENT line just
// comes back to full volume and queued URGENT lines stay. force:true clears everything.
export function stop({ force = false } = {}) {
  queue = force ? [] : queue.filter((q) => q.priority === PRIORITY.URGENT);
  if (current && (force || current.priority !== PRIORITY.URGENT)) finish(current, true);
  else unduck();
}

export function isSpeaking() { return !!current; }
export function isDucked() { return ducked; }

/** texts for the echo guard: currently playing + last 2 spoken */
export function recentSpoken() { return [current?.text, ...history].filter(Boolean); }

// barge-in glue (§1.2b): duck as soon as the user starts talking, restore on a misfire
on('speech:start', () => { if (current) duck(); });
on('speech:misfire', () => unduck());

// Mic + Silero VAD -> /api/stt, or Web Speech fallback (PLAN.md §1.1). Owner: agent D.
// Emits: speech:start, speech:misfire, transcript {text, lang, durationMs, source}
// speech:misfire also fires when a segment is dropped (too short/long, empty, stt error),
// so the speaker always unducks.
import * as api from '../api.js';
import { on, emit } from '../bus.js';

// keep in sync with the script tags in index.html / audiotest.html
const ORT_BASE = 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/';
const VAD_BASE = 'https://cdn.jsdelivr.net/npm/@ricky0123/vad-web@0.0.31/dist/';
const LANG_TAG = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };
// base = normal threshold, talk = while chiku is speaking (leftover echo scores lower)
const PRESETS = {
  normal: { base: 0.6, talk: 0.8, redemptionMs: 600, minSpeechMs: 250 },
  bike: { base: 0.75, talk: 0.9, redemptionMs: 700, minSpeechMs: 350 }, // wind noise
};
const MIC = { audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } };

let opts = { lang: 'en', getPhase: () => 'IDLE', preset: 'normal' };
let mode = null; // 'vad' | 'webspeech' | null
let vadInst = null, stream = null, rec = null;
let running = false, recovering = false, threshold = PRESETS.normal.base;
let offs = [];

export function encodeWav(samples, sampleRate = 16000) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buf);
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); str(8, 'WAVE');
  str(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sampleRate, true); v.setUint32(28, sampleRate * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  str(36, 'data'); v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return buf;
}

/** @returns {'drop_short'|'drop_long'|'stt'} */
export function segmentAction(durationMs, phase) {
  if (durationMs < 300) return 'drop_short';
  if (phase === 'NAVIGATING' && durationMs > 12000) return 'drop_long';
  return 'stt';
}

const shortLang = (l) => (l ? String(l).slice(0, 2).toLowerCase() : null);

export function getMode() { return mode; }

export async function start({ lang = 'en', useWebSpeech = false, getPhase, preset } = {}) {
  opts = { ...opts, lang, ...(getPhase && { getPhase }), ...(preset && { preset }) };
  if (running) stop();
  running = true;
  offs = [
    on('speak:start', () => setThreshold(PRESETS[opts.preset].talk)),
    on('speak:end', () => setThreshold(PRESETS[opts.preset].base)),
  ];
  threshold = PRESETS[opts.preset].base;
  if (!useWebSpeech && (await startVad())) return 'vad';
  startWebSpeech();
  return mode;
}

export function setLang(lang) {
  opts.lang = lang;
  if (rec) { rec.lang = LANG_TAG[lang] || lang; rec.stop(); } // onend restarts with the new lang
}

export function setPreset(name) {
  if (!PRESETS[name]) return;
  opts.preset = name;
  const p = PRESETS[name];
  vadInst?.setOptions({ redemptionMs: p.redemptionMs, minSpeechMs: p.minSpeechMs });
  setThreshold(p.base);
}

export function setThreshold(positiveSpeechThreshold) {
  threshold = positiveSpeechThreshold;
  vadInst?.setOptions({ positiveSpeechThreshold, negativeSpeechThreshold: positiveSpeechThreshold - 0.15 });
}

export function stop() {
  running = false;
  offs.forEach((off) => off());
  offs = [];
  stopVad();
  if (rec) { rec.onend = null; try { rec.abort(); } catch {} rec = null; }
  if (typeof navigator !== 'undefined' && navigator.mediaDevices) navigator.mediaDevices.ondevicechange = null;
  mode = null;
  emit('status', { key: 'mic', state: 'off', note: 'stopped' });
}

function stopVad() {
  const v = vadInst;
  vadInst = null;
  v?.destroy().catch(() => {});
  stream?.getTracks().forEach((t) => { t.onended = null; t.stop(); });
  stream = null;
}

async function startVad() {
  if (!globalThis.vad?.MicVAD || !navigator.mediaDevices?.getUserMedia) return false;
  try {
    stream = await navigator.mediaDevices.getUserMedia(MIC);
    stream.getAudioTracks().forEach((t) => { t.onended = recover; });
    navigator.mediaDevices.ondevicechange = () => setTimeout(recover, 500); // bt headset in/out
    const p = PRESETS[opts.preset];
    vadInst = await globalThis.vad.MicVAD.new({
      model: 'v5', // 32 ms frames, so speech start (and the duck) comes quicker than legacy
      baseAssetPath: VAD_BASE,
      onnxWASMBasePath: ORT_BASE,
      startOnLoad: false,
      getStream: async () => stream,
      pauseStream: async () => {},
      resumeStream: async () => stream,
      positiveSpeechThreshold: threshold,
      negativeSpeechThreshold: threshold - 0.15,
      redemptionMs: p.redemptionMs,
      minSpeechMs: p.minSpeechMs,
      preSpeechPadMs: 300,
      onSpeechStart: () => emit('speech:start', {}),
      onVADMisfire: () => emit('speech:misfire', {}),
      onSpeechEnd: onSegment,
    });
    await vadInst.start();
    mode = 'vad';
    emit('status', { key: 'mic', state: 'ok', note: 'vad' });
    return true;
  } catch (e) {
    console.warn('vad unavailable, using web speech', e);
    stopVad();
    return false;
  }
}

async function recover() {
  if (!running || mode !== 'vad' || recovering) return;
  recovering = true;
  emit('status', { key: 'mic', state: 'warn', note: 'reconnecting' });
  stopVad();
  try { if (running && !(await startVad())) startWebSpeech(); } finally { recovering = false; }
}

async function onSegment(audio) {
  const durationMs = Math.round(audio.length / 16);
  if (segmentAction(durationMs, opts.getPhase()) !== 'stt') { emit('speech:misfire', {}); return; }
  try {
    const res = await api.stt(new Blob([encodeWav(audio)], { type: 'audio/wav' }), opts.lang);
    const text = (res.text || '').trim();
    if (!text) { emit('speech:misfire', {}); return; }
    emit('transcript', { text, lang: shortLang(res.lang) || opts.lang, durationMs, source: res.provider || 'sarvam' });
  } catch (e) {
    emit('speech:misfire', {});
    if (e?.status === 501 || e?.status === 503) {
      emit('status', { key: 'stt', state: 'warn', note: 'browser' });
      if (running && mode === 'vad') { stopVad(); startWebSpeech(); }
    } else {
      emit('status', { key: 'stt', state: 'warn', note: 'stt failed' });
    }
  }
}

function startWebSpeech() {
  const SR = globalThis.SpeechRecognition || globalThis.webkitSpeechRecognition;
  if (!SR) {
    mode = null;
    emit('status', { key: 'mic', state: 'off', note: 'no speech recognition in this browser' });
    return;
  }
  mode = 'webspeech';
  let inUtt = false, t0 = 0;
  rec = new SR();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = LANG_TAG[opts.lang] || opts.lang;
  rec.onresult = (e) => {
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i];
      if (!inUtt) { inUtt = true; t0 = Date.now(); emit('speech:start', {}); }
      if (r.isFinal) {
        inUtt = false;
        const text = r[0].transcript.trim();
        if (text) emit('transcript', { text, lang: opts.lang, durationMs: Date.now() - t0, source: 'webspeech' });
        else emit('speech:misfire', {});
      }
    }
  };
  rec.onerror = (e) => {
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
      running = false;
      emit('status', { key: 'mic', state: 'off', note: 'mic denied' });
    }
  };
  rec.onend = () => {
    if (inUtt) { inUtt = false; emit('speech:misfire', {}); }
    if (running && mode === 'webspeech') setTimeout(() => { try { rec?.start(); } catch {} }, 250);
  };
  rec.start();
  emit('status', { key: 'mic', state: 'warn', note: 'browser speech' });
}

// Addressee gate: optional "chiku", echo guard, passengers rule (PLAN.md §1.2). Owner: agent D.
// Consumes transcript, emits gate:accepted {text, lang, forced} or gate:dropped {text, reason}.
// The backend /api/turn makes the real addressed / not_for_me call; this only filters.
import { on, emit } from '../bus.js';
import * as speaker from './speaker.js';

export const FOLLOWUP_MS = 8000;
const NAME_VARIANTS = ['chiku', 'chikoo', 'cheeku', 'चीकू', 'चिकू', 'ચીકુ', 'ચિકુ'];
const FILLERS = new Set(['hey', 'hi', 'hello', 'ok', 'okay', 'arre', 'are', 'oye', 'ae', 'ए', 'अरे', 'ओए', 'હે', 'અરે']);

export function normalize(text) {
  return String(text || '').toLowerCase()
    .replace(/[^\p{L}\p{N}\p{M}\s]/gu, ' ')
    .replace(/\s+/g, ' ').trim();
}

function lcs(a, b) {
  let prev = new Array(b.length + 1).fill(0);
  for (let i = 1; i <= a.length; i++) {
    const cur = new Array(b.length + 1).fill(0);
    for (let j = 1; j <= b.length; j++) {
      cur[j] = a[i - 1] === b[j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], cur[j - 1]);
    }
    prev = cur;
  }
  return prev[b.length];
}

// difflib-style ratio: 2 * matches / total length, on normalized text
export function ratio(a, b) {
  a = [...normalize(a)]; b = [...normalize(b)];
  if (!a.length && !b.length) return 1;
  if (!a.length || !b.length) return 0;
  return (2 * lcs(a, b)) / (a.length + b.length);
}

// best ratio of the shorter text against same-length word windows of the longer one,
// since the mic usually catches only a slice of what chiku said
export function partialRatio(a, b) {
  let s = normalize(a).split(' '), l = normalize(b).split(' ');
  if (s.length > l.length) [s, l] = [l, s];
  const short = s.join(' ');
  let best = ratio(short, l.join(' '));
  for (let i = 0; i + s.length <= l.length; i++) {
    best = Math.max(best, ratio(short, l.slice(i, i + s.length).join(' ')));
  }
  return best;
}

export function isEcho(text, recentSpoken = []) {
  const t = normalize(text);
  if (!t) return false;
  // very short replies ("haan", "ok") would match inside any long line, so compare them whole
  const partial = t.split(' ').length >= 3;
  return recentSpoken.filter(Boolean).some((line) =>
    (partial ? partialRatio(t, line) : ratio(t, line)) >= 0.6);
}

/** @returns {{text:string, forced:boolean}} */
export function stripWakeWord(text) {
  const raw = String(text || '').trim().split(/\s+/).filter(Boolean);
  for (let i = 0; i < Math.min(3, raw.length); i++) {
    const tok = normalize(raw[i]);
    if (!tok) continue;
    if (NAME_VARIANTS.some((v) => ratio(tok, v) >= 0.75)) {
      // drop the name and any "hey"/"ok" before it
      const before = raw.slice(0, i).filter((w) => !FILLERS.has(normalize(w)));
      const rest = [...before, ...raw.slice(i + 1)].join(' ').replace(/^[\s,.!?।]+/, '').trim();
      return { text: rest, forced: true };
    }
  }
  return { text: String(text || '').trim(), forced: false };
}

/**
 * pure decision for one transcript.
 * @returns {{accept:boolean, text:string, forced:boolean, reason:string|null}}
 */
export function decide({ text, phase, passengers = false, inFollowup = false, recentSpoken = [] }) {
  const { text: clean, forced } = stripWakeWord(text);
  if (forced) return { accept: true, text: clean, forced, reason: null }; // chiku never says its own name
  if (!normalize(clean)) return { accept: false, text: clean, forced, reason: 'empty' };
  if (isEcho(clean, recentSpoken)) return { accept: false, text: clean, forced, reason: 'echo' };
  if (passengers && phase === 'NAVIGATING' && !inFollowup) {
    return { accept: false, text: clean, forced, reason: 'passengers' };
  }
  return { accept: true, text: clean, forced, reason: null };
}

let followupUntil = 0;
let offs = [];

// dialog can also call this after a question that isn't spoken through speaker
export function openFollowup(ms = FOLLOWUP_MS) { followupUntil = Date.now() + ms; }
export function inFollowup() { return Date.now() < followupUntil; }

export function init({ getPhase = () => 'IDLE', getSettings = () => ({}) } = {}) {
  offs.forEach((off) => off());
  offs = [
    // any finished app line except low-priority info opens the follow-up window
    on('speak:end', ({ priority }) => { if (priority !== speaker.PRIORITY.LOW) openFollowup(); }),
    on('transcript', ({ text, lang }) => {
      const d = decide({
        text, phase: getPhase(), passengers: !!getSettings().passengers,
        inFollowup: inFollowup(), recentSpoken: speaker.recentSpoken(),
      });
      if (d.accept) {
        if (d.forced && !d.text) openFollowup(); // just "chiku" -> listen for the next bit
        emit('gate:accepted', { text: d.text, lang: lang || getSettings().lang || 'en', forced: d.forced });
      } else {
        speaker.unduck(); // echo or not for us -> carry on at full volume
        emit('gate:dropped', { text: d.text, reason: d.reason });
      }
    }),
  ];
}

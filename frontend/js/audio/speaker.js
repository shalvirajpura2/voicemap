// Priority queue TTS with duck/unduck/stop, cache, prefetch, speechSynthesis fallback (PLAN.md §1.3). Owner: agent D.
export const PRIORITY = { URGENT: 3, NORMAL: 2, LOW: 1 };

export function unlock() {
  throw new Error('not implemented: speaker.unlock');
}

/** @returns {string} id */
export function say(text, { lang, priority = PRIORITY.NORMAL }) {
  throw new Error('not implemented: speaker.say');
}

export function prefetch(text, lang) {
  throw new Error('not implemented: speaker.prefetch');
}

export function duck(level = 0.2) {
  throw new Error('not implemented: speaker.duck');
}

export function unduck() {
  throw new Error('not implemented: speaker.unduck');
}

export function stop() {
  throw new Error('not implemented: speaker.stop');
}

export function isSpeaking() {
  throw new Error('not implemented: speaker.isSpeaking');
}

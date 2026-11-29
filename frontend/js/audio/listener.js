// Mic + Silero VAD -> /api/stt, or Web Speech fallback (PLAN.md §1.1). Owner: agent D.
// Emits: speech:start, speech:misfire, transcript {text, lang, durationMs, source}
export async function start({ lang, useWebSpeech }) {
  throw new Error('not implemented: listener.start');
}

export function setThreshold(positiveSpeechThreshold) {
  throw new Error('not implemented: listener.setThreshold');
}

export function stop() {
  throw new Error('not implemented: listener.stop');
}

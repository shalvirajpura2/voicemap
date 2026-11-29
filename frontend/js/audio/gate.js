// Addressee gate: follow-up window, optional 'VoiceMap', echo guard (PLAN.md §1.2). Owner: agent D.
// Consumes transcript, emits gate:accepted {text, lang} or drops silently.
export function init({ getPhase, getSettings }) {
  throw new Error('not implemented: gate.init');
}

export function isEcho(text, recentSpoken) {
  throw new Error('not implemented: gate.isEcho');
}

export function stripWakeWord(text) {
  throw new Error('not implemented: gate.stripWakeWord');
}

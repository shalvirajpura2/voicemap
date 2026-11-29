// WebAudio-generated cues (PLAN.md §1.2), no asset files. Owner: agent D.
// they skip the speaker's duck gain so they're always audible.
import { audioContext } from './speaker.js';

function tone({ freq, to = freq, dur, vol, type = 'sine', at = 0 }) {
  const ctx = audioContext();
  if (!ctx) return;
  const t = ctx.currentTime + at;
  const osc = ctx.createOscillator();
  const g = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  osc.frequency.exponentialRampToValueAtTime(to, t + dur);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(vol, t + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  osc.connect(g).connect(ctx.destination);
  osc.start(t);
  osc.stop(t + dur + 0.02);
}

export function ding() {
  tone({ freq: 880, dur: 0.12, vol: 0.12 });
  tone({ freq: 1320, dur: 0.18, vol: 0.1, at: 0.08 });
}

let tickTimer = null;
export function thinking(on) {
  clearInterval(tickTimer);
  tickTimer = null;
  if (on) tickTimer = setInterval(() => tone({ freq: 1800, dur: 0.03, vol: 0.04 }), 600);
}

export function error() {
  tone({ freq: 240, to: 170, dur: 0.35, vol: 0.12, type: 'triangle' });
}

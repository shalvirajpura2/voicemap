// PURE: decide which announcements fire (PLAN.md §7.2). Owner: agent E. Tested in tests/announcer.test.js.
const P = { URGENT: 3, NORMAL: 2, LOW: 1 }; // same numbers as speaker.PRIORITY
const FLOOR = { car: 8, two_wheeler: 6, foot: 1.2 };
const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));

const BRIDGE = {
  en: { up: 'Go up the flyover ahead.', below: "Don't take the flyover, stay below on the service road." },
  hi: { up: 'आगे फ्लाईओवर के ऊपर जाइए।', below: 'फ्लाईओवर पर मत चढ़िए, नीचे सर्विस रोड पर रहिए।' },
  gu: { up: 'આગળ ફ્લાયઓવર પર ચઢો.', below: 'ફ્લાયઓવર પર ન ચઢો, નીચે સર્વિસ રોડ પર રહો.' },
};

export function thresholds(speed, mode = 'car') {
  if (mode === 'foot') return { prepare: 80, approach: 25, gap: 0, bridge: 0 };
  const v = Math.max(speed || 0, FLOOR[mode] ?? FLOOR.car);
  return { prepare: clamp(v * 25, 200, 800), approach: clamp(v * 8, 60, 200), gap: 40, bridge: clamp(v * 15, 150, 400) };
}

const round = (m) => (m < 100 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 50) * 50);
const LEAD_DIST = /^(\D{0,10}?)(\d+)(\s*(?:metres|meters|metre|meter|मीटर|મીટર|m(?![a-z])))/u;

// "In 300 metres, ..." was rendered at route time; say the distance we actually have left
export function liveDistance(text, d) {
  if (!text || d >= 1000) return text;
  return text.replace(LEAD_DIST, (_, pre, _n, unit) => `${pre}${round(d)}${unit}`);
}

/** @returns {{key:string, text:string, priority:number}[]} */
export function decide(progress, route, { mode = 'car', verbosity = 'normal', announced = new Set(), lang = 'en' } = {}) {
  const out = [];
  const fire = (key, text, priority) => { if (text && !announced.has(key)) out.push({ key, text, priority }); };
  const th = thresholds(progress.speed_mps, mode);
  const quiet = verbosity === 'quiet';
  const i = progress.step_i;
  const step = route.steps[i];

  if (step) {
    const d = step.at_m - progress.at_m;
    // weak gps: a landmark could be the wrong one, so fall back to the plain provider line
    const plain = progress.accuracy_m > 50 && step.landmark && step.fallback_text;
    if (d < 0) {
      // behind us (past the last step) -> never speak
    } else if (d <= th.approach) {
      if (step.type !== 'arrive') fire(`${i}:approach`, plain || step.text.approach, P.URGENT); // navigator owns arrival
    } else if (!quiet && d <= th.prepare && d > th.approach + th.gap) {
      fire(`${i}:prepare`, plain || liveDistance(step.text.prepare, d), P.NORMAL);
    }

    const prev = route.steps[i - 1];
    if (!quiet && prev?.text.continue && d > 1000 && progress.at_m - prev.at_m < 150) {
      fire(`${i - 1}:continue`, prev.text.continue, P.LOW);
    }
  }

  if (mode !== 'foot') {
    (route.bridges || []).forEach((b, j) => {
      const d = b.start_m - progress.at_m;
      const line = (BRIDGE[lang] || BRIDGE.en)[b.relation === 'on_route' ? 'up' : 'below'];
      if (d >= 0 && d <= th.bridge) fire(`b${j}:bridge`, line, P.URGENT);
    });
  }
  return out;
}

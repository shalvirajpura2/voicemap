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

// port of instructions.distance_words (agent B), so live lines match the route-time ones
const UNITS = { en: ['metres', 'kilometre', 'kilometres'], hi: ['मीटर', 'किलोमीटर', 'किलोमीटर'], gu: ['મીટર', 'કિલોમીટર', 'કિલોમીટર'] };
const KM_WORDS = { hi: { 1.5: 'डेढ़', 2.5: 'ढाई' }, gu: { 1.5: 'દોઢ', 2.5: 'અઢી' } };
const halfUp = (x, to) => Math.floor(x / to + 0.5) * to;

export function distanceWords(m, lang = 'en') {
  const [metres, km1, kms] = UNITS[lang] || UNITS.en;
  m = Math.max(Number(m) || 0, 0);
  const n = m < 100 ? halfUp(m, 10) : halfUp(m, 50);
  if (n < 1000) return `${Math.max(n, 10)} ${metres}`;
  const km = halfUp(m, 100) / 1000;
  const word = KM_WORDS[lang]?.[km];
  if (word) return `${word} ${kms}`;
  return `${km} ${km === 1 ? km1 : kms}`;
}

const LEAD_DIST = /^(In\s+)?(?:\d+(?:\.\d+)?|डेढ़|ढाई|દોઢ|અઢી)\s*(?:metres|meters|kilometres|kilometre|km|मीटर|किलोमीटर|મીટર|કિલોમીટર)/u;

// prepare lines start with the distance rendered at route time; say what's actually left
export function liveDistance(text, d, lang = 'en') {
  if (!text) return text;
  return text.replace(LEAD_DIST, (_, pre = '') => `${pre}${distanceWords(d, lang)}`);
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
      fire(`${i}:prepare`, plain || liveDistance(step.text.prepare, d, lang), P.NORMAL);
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

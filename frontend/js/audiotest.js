// standalone harness for the audio loop (PLAN.md §11, agent D). Plays a long line, logs vad/duck/gate.
import * as api from './api.js';
import { on } from './bus.js';
import * as speaker from './audio/speaker.js';
import * as listener from './audio/listener.js';
import * as gate from './audio/gate.js';
import * as earcons from './audio/earcons.js';

const $ = (id) => document.getElementById(id);
const t0 = performance.now();
const stamp = () => ((performance.now() - t0) / 1000).toFixed(3);

function log(id, msg) {
  const li = document.createElement('li');
  li.innerHTML = `<span class="t">${stamp()}</span> `;
  li.append(msg);
  $(id).prepend(li);
}

const LONG = {
  en: 'In about eight hundred metres you will reach the big crossroads near the HP petrol pump, keep to the left lane, go past the temple on your right, and then take the second exit at the roundabout towards the river front road.',
  hi: 'लगभग आठ सौ मीटर बाद आप HP पेट्रोल पंप के पास बड़े चौराहे पर पहुँचेंगे, बाईं लेन में रहिए, दाईं ओर मंदिर के आगे से निकलिए, और फिर गोल चक्कर पर दूसरा निकास लीजिए।',
  gu: 'લગભગ આઠસો મીટર પછી તમે HP પેટ્રોલ પંપ પાસે મોટા ચાર રસ્તા પર પહોંચશો, ડાબી લેનમાં રહો, જમણી બાજુ મંદિર પછી આગળ વધો, અને પછી ગોળ ચક્કર પર બીજો રસ્તો લો.',
};
const URGENT = { en: 'Turn left now, just after the petrol pump.', hi: 'पेट्रोल पंप के ठीक बाद, अब बाएँ मुड़िए।', gu: 'પેટ્રોલ પંપ પછી તરત, હવે ડાબે વળો.' };

const lang = () => $('lang').value;
const settings = () => ({ lang: lang(), passengers: $('passengers').checked });

function setState() {
  const s = $('state');
  const talking = speaker.isSpeaking(), d = speaker.isDucked();
  s.className = vadSpeech ? (d ? 'ducked' : 'speech') : talking ? 'talking' : '';
  s.textContent = `${listener.getMode() || 'mic off'} · ${vadSpeech ? 'you are talking' : 'quiet'} · `
    + (talking ? (d ? 'chiku ducked' : 'chiku speaking') : 'chiku silent');
}

let vadSpeech = false;
on('speech:start', () => {
  vadSpeech = true;
  // speaker's handler already ran synchronously on this event, so the duck is in place now.
  // real latency = vad detection (one 32 ms frame + onset) + ~45 ms gain ramp; judge it by ear
  log('log-duck', speaker.isDucked() ? 'speech:start -> ducked to 20%' : 'speech:start, nothing playing');
  setState();
});
on('speech:misfire', () => { vadSpeech = false; log('log-duck', 'speech:misfire -> unduck'); setState(); });
on('transcript', (t) => {
  vadSpeech = false;
  log('log-tr', `[${t.source}/${t.lang} ${t.durationMs} ms] ${t.text}`);
  setState();
});
on('gate:accepted', (g) => { log('log-gate', `accepted${g.forced ? ' (name)' : ''}: ${g.text || '(just the name)'}`); reply(g); });
on('gate:dropped', (g) => { log('log-gate', `dropped [${g.reason}]: ${g.text}`); setState(); });
on('speak:start', (s) => { log('log-spk', `speak:start ${s.id} p${s.priority}: ${s.text.slice(0, 50)}…`); setState(); });
on('speak:end', (s) => { log('log-spk', `speak:end ${s.id}${s.interrupted ? ' (interrupted)' : ''}`); setState(); });
on('status', (s) => log('log-spk', `status ${s.key}=${s.state} ${s.note || ''}`));

// stands in for the lead's dialog.js: try /api/turn, else a tiny local answer
async function reply({ text, lang: l }) {
  if (!text) return;
  const tick = setTimeout(() => earcons.thinking(true), 1200);
  try {
    let r = null, intent = 'local';
    try {
      const res = await api.turn({
        text, lang: l, phase: $('phase').value, route_id: null, progress: null, candidates: null,
        position: null, settings_lang: lang(), last_app_lines: speaker.recentSpoken(),
      });
      intent = res.intent; r = res.reply;
    } catch {
      r = { text: /far|door|dur|दूर|દૂર/i.test(text) ? 'About two kilometres to go.' : `I heard: ${text}`, lang: l };
    }
    log('log-gate', `turn -> ${intent}`);
    if (!r) { speaker.unduck(); return; } // not_for_me: carry on talking
    speaker.stop();
    earcons.ding();
    speaker.say(r.text, { lang: r.lang || l });
  } finally {
    clearTimeout(tick);
    earcons.thinking(false);
  }
}

async function startListening() {
  const mode = await listener.start({
    lang: lang(), useWebSpeech: $('webspeech').checked, getPhase: () => $('phase').value,
    preset: $('bike').checked ? 'bike' : 'normal',
  });
  log('log-duck', `listener mode: ${mode || 'none'}`);
  setState();
}

$('start').onclick = async () => {
  speaker.unlock();
  $('start').hidden = true;
  gate.init({ getPhase: () => $('phase').value, getSettings: settings });
  speaker.setForceBrowser($('browsertts').checked);
  await startListening();
  speaker.say(LONG[lang()], { lang: lang() });
};
$('long').onclick = () => speaker.say(LONG[lang()], { lang: lang() });
$('urgent').onclick = () => speaker.say(URGENT[lang()], { lang: lang(), priority: speaker.PRIORITY.URGENT });
$('stop').onclick = () => speaker.stop({ force: true });
$('ding').onclick = () => earcons.ding();
let ticking = false;
$('tick').onclick = () => earcons.thinking((ticking = !ticking));
$('err').onclick = () => earcons.error();
$('clear').onclick = () => document.querySelectorAll('ol').forEach((o) => { o.innerHTML = ''; });
$('browsertts').onchange = (e) => speaker.setForceBrowser(e.target.checked);
$('bike').onchange = (e) => listener.setPreset(e.target.checked ? 'bike' : 'normal');
$('lang').onchange = () => listener.setLang(lang());
$('webspeech').onchange = () => { if (listener.getMode()) startListening(); };

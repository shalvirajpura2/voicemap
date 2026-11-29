// node --test frontend/js/tests. Owner: agent D.
import test from 'node:test';
import assert from 'node:assert/strict';
import { ratio, isEcho, stripWakeWord, decide, normalize } from '../audio/gate.js';

const LINE = 'In 300 metres, turn left after the HP petrol pump on your right.';

test('normalize drops case and punctuation, keeps indic marks', () => {
  assert.equal(normalize('  Turn LEFT, now!! '), 'turn left now');
  assert.equal(normalize('बाएँ मुड़िए।'), 'बाएँ मुड़िए');
});

test('ratio is 1 for same text, low for unrelated', () => {
  assert.equal(ratio('Turn left', 'turn left.'), 1);
  assert.ok(ratio('how far is it', LINE) < 0.6);
});

test('echo: full line, slice of the line, and stt-garbled slice', () => {
  assert.ok(isEcho('in 300 metres turn left after the HP petrol pump on your right', [LINE]));
  assert.ok(isEcho('turn left after the petrol pump', [LINE]));
  assert.ok(isEcho('turn lift after the hp petrol bump', [LINE]));
  assert.ok(isEcho('पेट्रोल पंप के बाद बाएँ', ['300 मीटर बाद, दाईं ओर HP पेट्रोल पंप के बाद बाएँ मुड़िए।']));
});

test('not echo: real questions and short replies', () => {
  assert.equal(isEcho('how far is it', [LINE]), false);
  assert.equal(isEcho('am I going the right way', [LINE, 'ISKCON Temple, 4.2 km away. Shall I start?']), false);
  assert.equal(isEcho('haan', ['ISKCON Temple, 4.2 km away. Shall I start?']), false);
  assert.equal(isEcho('ok', [LINE]), false);
  assert.equal(isEcho('anything', []), false);
});

test('stripWakeWord handles variants, scripts and hey', () => {
  assert.deepEqual(stripWakeWord('Chiku, how far is it?'), { text: 'how far is it?', forced: true });
  assert.deepEqual(stripWakeWord('hey cheeku kitna door hai'), { text: 'kitna door hai', forced: true });
  assert.deepEqual(stripWakeWord('ok chikoo where am i'), { text: 'where am i', forced: true });
  assert.deepEqual(stripWakeWord('चीकू कितना दूर है'), { text: 'कितना दूर है', forced: true });
  assert.deepEqual(stripWakeWord('ચિકુ કેટલું દૂર છે'), { text: 'કેટલું દૂર છે', forced: true });
  assert.equal(stripWakeWord('Chicku how far').forced, true); // stt spelling drift
  assert.equal(stripWakeWord('bhai chiku is it left').text, 'bhai is it left');
});

test('stripWakeWord leaves normal speech and late names alone', () => {
  assert.deepEqual(stripWakeWord('how far is it'), { text: 'how far is it', forced: false });
  assert.equal(stripWakeWord('chicken biryani khana hai').forced, false);
  assert.equal(stripWakeWord('I told you this is the right way chiku').forced, false);
});

test('decide: echo dropped, name forces accept even over echo', () => {
  assert.equal(decide({ text: 'turn left after the petrol pump', recentSpoken: [LINE] }).reason, 'echo');
  const d = decide({ text: 'chiku turn left after the petrol pump?', recentSpoken: [LINE] });
  assert.equal(d.accept, true);
  assert.equal(d.forced, true);
});

test('decide: passengers on board during navigation needs name or follow-up', () => {
  const base = { text: 'how far is it', phase: 'NAVIGATING', passengers: true };
  assert.equal(decide(base).reason, 'passengers');
  assert.equal(decide({ ...base, inFollowup: true }).accept, true);
  assert.equal(decide({ ...base, text: 'chiku how far is it' }).accept, true);
  assert.equal(decide({ ...base, phase: 'IDLE' }).accept, true);
  assert.equal(decide({ ...base, passengers: false }).accept, true);
});

test('decide: empty text dropped, bare name accepted with empty text', () => {
  assert.equal(decide({ text: '  ...  ' }).reason, 'empty');
  assert.deepEqual(decide({ text: 'Chiku?' }), { accept: true, text: '', forced: true, reason: null });
});

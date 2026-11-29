// node --test frontend/js/tests. Owner: agent D. Queue rules with a fake speechSynthesis.
import test from 'node:test';
import assert from 'node:assert/strict';

const spoken = [];
globalThis.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
globalThis.speechSynthesis = {
  paused: false,
  getVoices: () => [{ lang: 'hi-IN', name: 'hindi' }, { lang: 'en_IN', name: 'english' }],
  speak(u) { spoken.push(u); },
  cancel() {}, pause() { this.paused = true; }, resume() { this.paused = false; },
};

const sp = await import('../audio/speaker.js');
const { on, emit } = await import('../bus.js');
sp.setForceBrowser(true);
const tick = () => new Promise((r) => setTimeout(r, 0));
const events = [];
on('speak:start', (e) => events.push(['start', e.id]));
on('speak:end', (e) => events.push(['end', e.id, e.interrupted]));
const endCurrent = () => spoken.at(-1).onend?.();

test('urgent interrupts normal, interrupted line is dropped and still ends', async () => {
  events.length = 0;
  const a = sp.say('in 300 metres turn left', { lang: 'en' });
  const low = sp.say('continue for 2 km', { lang: 'en', priority: sp.PRIORITY.LOW });
  await tick();
  const u = sp.say('turn left now', { lang: 'en', priority: sp.PRIORITY.URGENT });
  await tick();
  assert.deepEqual(events, [['start', a], ['end', a, true], ['start', u]]);
  assert.equal(spoken.at(-1).lang, 'en-IN');
  assert.equal(spoken.at(-1).voice.name, 'english');
  endCurrent(); await tick(); // urgent done -> low plays next, normal is gone
  assert.deepEqual(events.slice(3), [['end', u, false], ['start', low]]);
  endCurrent(); await tick();
  assert.equal(sp.isSpeaking(), false);
});

test('higher priority jumps the queue but does not cut normal', async () => {
  events.length = 0;
  const a = sp.say('one', { lang: 'hi' });
  const l = sp.say('low', { lang: 'hi', priority: sp.PRIORITY.LOW });
  const n = sp.say('two', { lang: 'hi' });
  await tick();
  assert.equal(spoken.at(-1).voice.name, 'hindi');
  endCurrent(); await tick();
  endCurrent(); await tick();
  endCurrent(); await tick();
  assert.deepEqual(events.filter((e) => e[0] === 'start').map((e) => e[1]), [a, n, l]);
});

test('stop keeps urgent lines, force clears everything; recentSpoken tracks lines', async () => {
  events.length = 0;
  const n = sp.say('answer', { lang: 'en' });
  await tick();
  const u = sp.say('turn right now', { lang: 'en', priority: sp.PRIORITY.URGENT });
  await tick();
  sp.say('queued answer', { lang: 'en' });
  sp.stop(); // urgent is playing -> keeps playing, queued normal dropped
  assert.equal(sp.isSpeaking(), true);
  assert.deepEqual(sp.recentSpoken().slice(0, 1), ['turn right now']);
  sp.stop({ force: true });
  await tick();
  assert.equal(sp.isSpeaking(), false);
  assert.deepEqual(events, [['start', n], ['end', n, true], ['start', u], ['end', u, true]]);
});

test('barge-in: speech:start pauses synth, misfire resumes', async () => {
  sp.say('long answer here', { lang: 'en' });
  await tick();
  emit('speech:start', {});
  assert.equal(speechSynthesis.paused, true);
  assert.equal(sp.isDucked(), true);
  emit('speech:misfire', {});
  assert.equal(speechSynthesis.paused, false);
  sp.stop({ force: true });
});

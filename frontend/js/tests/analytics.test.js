// node --test "frontend/js/tests/*.test.js"
import test from 'node:test';
import assert from 'node:assert/strict';
import { emit } from '../bus.js';
import { wire } from '../analytics.js';

test('tracks trips and questions, never places or words', () => {
  const sent = [];
  globalThis.umami = { track: (name, data) => sent.push([name, data]) };
  const settings = { lang: 'gu', mode: 'two_wheeler' };
  wire(() => settings);

  emit('app:start', { settings });
  emit('phase', { phase: 'NAVIGATING' });
  emit('gps:fix', { lat: 23.05, lon: 72.51 });
  emit('turn', { intent: 'eta', lang: 'gu' });
  emit('turn', { intent: 'not_for_me', lang: 'hi' });
  emit('said', { text: 'Thaltej Police Choki પહેલાં, ડાબે વળો', lang: 'gu' });
  emit('voice', { muted: true });
  emit('nav:arrived', {});
  emit('phase', { phase: 'ARRIVED' });

  assert.deepEqual(sent.map(([n]) => n), ['start', 'trip_start', 'ask', 'chiku_muted', 'arrived']);
  const blob = JSON.stringify(sent);
  for (const leak of ['lat', 'lon', '23.05', 'Thaltej', 'text']) assert.ok(!blob.includes(leak), leak);
  delete globalThis.umami;
});

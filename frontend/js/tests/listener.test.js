// node --test frontend/js/tests. Owner: agent D.
import test from 'node:test';
import assert from 'node:assert/strict';
import { encodeWav, segmentAction } from '../audio/listener.js';

test('encodeWav writes a 16 kHz mono 16-bit header and clamps samples', () => {
  const v = new DataView(encodeWav(new Float32Array([0, 1, -1, 2]), 16000));
  const tag = (o) => String.fromCharCode(...[0, 1, 2, 3].map((i) => v.getUint8(o + i)));
  assert.equal(tag(0), 'RIFF');
  assert.equal(tag(8), 'WAVE');
  assert.equal(tag(36), 'data');
  assert.equal(v.getUint16(22, true), 1); // mono
  assert.equal(v.getUint32(24, true), 16000);
  assert.equal(v.getUint16(34, true), 16);
  assert.equal(v.getUint32(40, true), 8);
  assert.deepEqual([44, 46, 48, 50].map((o) => v.getInt16(o, true)), [0, 32767, -32768, 32767]);
});

test('segmentAction drops coughs always and monologues only while navigating', () => {
  assert.equal(segmentAction(250, 'IDLE'), 'drop_short');
  assert.equal(segmentAction(1500, 'NAVIGATING'), 'stt');
  assert.equal(segmentAction(13000, 'NAVIGATING'), 'drop_long');
  assert.equal(segmentAction(13000, 'IDLE'), 'stt');
});

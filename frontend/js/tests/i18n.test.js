// node --test frontend/js/tests  (PLAN.md §10). Owner: agent B.
import test from 'node:test';
import assert from 'node:assert/strict';
import { PHRASES, t } from '../i18n.js';

const KEYS = ['greet', 'where_to', 'rerouting', 'wrong_way', 'gps_weak', 'net_down', 'arrived',
  'mic_denied', 'key_not_set', 'didnt_catch', 'confirm_start'];
const SCRIPT = { hi: /[ऀ-ॿ]/, gu: /[઀-૿]/ };

test('every key exists in every language, in its own script', () => {
  for (const lang of ['en', 'hi', 'gu']) {
    for (const k of KEYS) {
      const s = PHRASES[lang][k];
      assert.ok(s && s.trim(), `${lang}.${k}`);
      if (SCRIPT[lang]) assert.match(s, SCRIPT[lang], `${lang}.${k}`);
      else assert.doesNotMatch(s, /[ऀ-૿]/, `en.${k}`);
    }
  }
});

test('the buddy never says its own name', () => {
  for (const lang of Object.keys(PHRASES)) {
    for (const s of Object.values(PHRASES[lang])) {
      assert.doesNotMatch(s, /chiku|chikoo|voicemap|चीकू|चिकू|ચીકુ|ચિકુ/i, s);
    }
  }
});

test('interpolates vars and drops missing ones', () => {
  assert.equal(t('confirm_start', 'en', { name: 'ISKCON Temple', dist: '4.2 kilometres' }),
    'ISKCON Temple, 4.2 kilometres away. Shall I start?');
  assert.equal(t('confirm_start', 'gu', { name: 'ISKCON', dist: '300 મીટર' }),
    'ISKCON, 300 મીટર દૂર છે. ચાલો, નીકળીએ?');
  assert.doesNotMatch(t('confirm_start', 'hi'), /\{/);
});

test('falls back to english for unknown lang or key', () => {
  assert.equal(t('where_to', 'ta'), PHRASES.en.where_to);
  assert.equal(t('nope', 'hi'), '');
});

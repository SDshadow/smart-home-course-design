import assert from 'node:assert/strict';
import test from 'node:test';

import { DENSITY_OPTIONS, entityTone, isEntityActive, STATE_TONES } from '../../src/constants/haTokens.js';

test('maps active states across controllable domains', () => {
  assert.equal(isEntityActive({ domain: 'light', state: 'on' }), true);
  assert.equal(isEntityActive({ domain: 'light', state: 'off' }), false);
  assert.equal(isEntityActive({ domain: 'cover', state: 'open' }), true);
  assert.equal(isEntityActive({ domain: 'cover', state: 'closed' }), false);
  assert.equal(isEntityActive({ domain: 'climate', state: 'cool' }), true);
  assert.equal(isEntityActive({ domain: 'climate', state: 'off' }), false);
  assert.equal(isEntityActive({ domain: 'media_player', state: 'on' }), true);
  assert.equal(isEntityActive({ domain: 'sensor', state: '29.5' }), false);
});

test('separates unavailable and unknown tones from inactive', () => {
  assert.equal(entityTone({ domain: 'sensor', state: 'unavailable' }), STATE_TONES.unavailable);
  assert.equal(entityTone({ domain: 'sensor', state: 'unknown' }), STATE_TONES.unknown);
  assert.equal(entityTone({ domain: 'sensor', state: '' }), STATE_TONES.unknown);
  assert.equal(entityTone({ domain: 'light', state: 'off' }), STATE_TONES.inactive);
  assert.equal(entityTone({ domain: 'light', state: 'on' }), STATE_TONES.active);
});

test('exposes comfortable and compact density tokens', () => {
  assert.deepEqual(
    DENSITY_OPTIONS.map((item) => item.id),
    ['comfortable', 'compact'],
  );
  assert.equal(DENSITY_OPTIONS[1].label, '紧凑');
});

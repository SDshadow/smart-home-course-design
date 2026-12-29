import assert from 'node:assert/strict';
import test from 'node:test';

import { historyCapability } from '../../src/utils/deviceHistory.js';

test('history curves default to logged writable numeric capabilities', () => {
  const cases = [
    [{ typeKey: 'ac' }, 'target_temp'],
    [{ typeKey: 'dehumidifier' }, 'target_humidity'],
    [{ typeKey: 'light' }, 'brightness'],
    [{ typeKey: 'curtain' }, 'opening'],
    [{ typeKey: 'socket' }, null],
    [{ typeKey: 'sensor' }, null],
  ];
  for (const [device, expected] of cases) {
    assert.equal(historyCapability(device), expected);
  }
});

test('selected history capability matches a writable numeric schema when provided', () => {
  const device = {
    typeKey: 'ac',
    capabilities: {
      current_temp: { type: 'float', writable: false },
      target_temp: { type: 'int', writable: true, unit: '℃' },
    },
  };
  const key = historyCapability(device);
  assert.equal(device.capabilities[key].writable, true);
  assert.equal(device.capabilities[key].type, 'int');
});

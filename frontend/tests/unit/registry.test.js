import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildStateMap,
  groupEntitiesByArea,
  registryEntityToCard,
} from '../../src/utils/registry.js';

const device = {
  id: '1',
  name: '客厅主灯',
  area_id: 'room_1',
  area_name: '客厅',
  type_key: 'light',
  online: true,
};

const registryEntity = {
  id: 1,
  entity_id: 'light.light_1',
  unique_id: 'light_light_1_light',
  name: '客厅主灯',
  domain: 'light',
  key: 'light',
  unit_of_measurement: null,
  device_class: null,
  available: true,
};

test('merges registry entity with HA state into the shared card shape', () => {
  const states = buildStateMap([
    {
      entity_id: 'light.light_1',
      state: 'on',
      attributes: { brightness_pct: 80 },
      last_changed: '2026-12-08T12:00:00',
      last_reported: '2026-12-08T12:00:00',
    },
  ]);
  const card = registryEntityToCard(
    registryEntity,
    states.get('light.light_1'),
    device,
  );

  assert.equal(card.entityId, 'light.light_1');
  assert.equal(card.state, 'on');
  assert.equal(card.attributes.brightness_pct, 80);
  assert.equal(card.lastChanged, '2026-12-08T12:00:00');
  assert.equal(card.device.areaName, '客厅');
  assert.equal(card.device.id, 1);
});

test('falls back to unknown when a registry entity has no state yet', () => {
  const card = registryEntityToCard(registryEntity, undefined, device);
  assert.equal(card.state, 'unknown');
  assert.deepEqual(card.attributes, {});
  assert.equal(card.available, true);
});

test('groups devices and entities by registry area including unassigned', () => {
  const entities = [
    { ...registryEntity, device_id: '1' },
    { ...registryEntity, id: 2, entity_id: 'sensor.free', device_id: '9' },
  ];
  const groups = groupEntitiesByArea(entities, [device]);

  assert.deepEqual([...groups.keys()].sort(), ['room_1', 'unassigned']);
  assert.equal(groups.get('room_1').devices.length, 1);
  assert.equal(groups.get('room_1').entities.length, 1);
  assert.equal(groups.get('unassigned').entities.length, 1);
});

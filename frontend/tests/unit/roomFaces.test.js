import assert from 'node:assert/strict';
import test from 'node:test';

import { buildRoomFaces } from '../../src/utils/roomFaces.js';

const wall = (id, x1, y1, x2, y2) => ({
  id,
  type: 'wall',
  start: [x1, y1],
  end: [x2, y2],
});

const furniture = (id, x, y, roomId, subType = 'table') => ({
  id,
  type: 'furniture',
  subType,
  x,
  y,
  width: 40,
  height: 40,
  roomId,
});

test('buildRoomFaces finds closed rooms and assigns floor annotations', () => {
  const objects = [
    wall('w1', 0, 0, 1000, 0),
    wall('w2', 1000, 0, 1000, 500),
    wall('w3', 1000, 500, 0, 500),
    wall('w4', 0, 500, 0, 0),
    wall('w5', 500, 0, 500, 500),
    furniture('a', 200, 250, 1),
    furniture('b', 800, 250, 2),
  ];
  const faces = buildRoomFaces(objects, { 1: '客厅', 2: '主卧' });

  assert.equal(faces.length, 2);
  const living = faces.find((face) => face.roomId === 1);
  const bedroom = faces.find((face) => face.roomId === 2);
  assert.ok(living);
  assert.ok(bedroom);
  assert.equal(living.floorKind, 'stoneWood');
  assert.equal(living.floorLabel, '石木地板');
  assert.equal(bedroom.floorKind, 'bedroomWood');
  assert.equal(bedroom.floorLabel, '木地板');
  assert.equal(living.area, 25);
  assert.equal(bedroom.area, 25);
});

test('buildRoomFaces keeps an open LDK as one annotated space', () => {
  const objects = [
    wall('w1', 0, 0, 1000, 0),
    wall('w2', 1000, 0, 1000, 500),
    wall('w3', 1000, 500, 0, 500),
    wall('w4', 0, 500, 0, 0),
    furniture('a', 200, 250, 1),
    furniture('b', 800, 250, 2),
  ];
  const faces = buildRoomFaces(objects, { 1: '客厅', 2: '餐厅' });

  assert.equal(faces.length, 1);
  assert.deepEqual([...faces[0].roomIds].sort(), [1, 2]);
  assert.equal(faces[0].floorKind, 'stoneWood');
});

test('buildRoomFaces returns an empty list for diagonal walls', () => {
  const objects = [
    wall('w1', 0, 0, 1000, 0),
    wall('w2', 1000, 0, 500, 500),
    wall('w3', 500, 500, 0, 0),
    furniture('a', 300, 200, 1),
  ];
  assert.deepEqual(buildRoomFaces(objects, { 1: '客厅' }), []);
});

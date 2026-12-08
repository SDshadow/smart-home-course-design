import assert from 'node:assert/strict';
import test from 'node:test';

import {
  applyCardLayout,
  defaultLayout,
  moveCard,
  moveSection,
  normalizeLayout,
  orderCardIds,
  reorderSection,
  toggleCard,
  toggleSection,
} from '../../src/utils/dashboardLayout.js';

test('normalizes section order, drops unknown ids and appends missing sections', () => {
  const layout = normalizeLayout({
    sections: [
      { id: 'automations', visible: false },
      { id: 'unknown', visible: true },
      { id: 'stats', visible: true },
      { id: 'automations', visible: true },
      null,
    ],
  });

  assert.deepEqual(
    layout.sections.map((item) => item.id),
    ['automations', 'stats', 'scenes', 'areas'],
  );
  assert.equal(layout.sections[0].visible, false);
  assert.equal(layout.sections[1].visible, true);
  assert.equal(layout.version, 1);
});

test('uses all visible sections for an empty or malformed payload', () => {
  assert.deepEqual(normalizeLayout(null), defaultLayout());
  assert.deepEqual(normalizeLayout({ sections: 'bad' }), defaultLayout());
});

test('moves sections within bounds and toggles visibility', () => {
  const layout = defaultLayout();
  const moved = moveSection(layout, 0, 1);
  assert.deepEqual(
    moved.sections.map((item) => item.id),
    ['scenes', 'stats', 'areas', 'automations'],
  );
  assert.equal(moveSection(layout, 0, -1), layout);
  assert.equal(moveSection(layout, 3, 1), layout);

  const hidden = toggleSection(layout, 'areas', false);
  assert.equal(hidden.sections.find((item) => item.id === 'areas').visible, false);
  assert.equal(layout.sections.find((item) => item.id === 'areas').visible, true);
});

test('reorders sections by drag index without mutating the source layout', () => {
  const layout = defaultLayout();
  const movedDown = reorderSection(layout, 0, 2);
  assert.deepEqual(
    movedDown.sections.map((item) => item.id),
    ['scenes', 'areas', 'stats', 'automations'],
  );

  const movedUp = reorderSection(layout, 3, 1);
  assert.deepEqual(
    movedUp.sections.map((item) => item.id),
    ['stats', 'automations', 'scenes', 'areas'],
  );

  assert.deepEqual(
    layout.sections.map((item) => item.id),
    ['stats', 'scenes', 'areas', 'automations'],
  );
});

test('ignores reorder calls with equal or out-of-range indexes', () => {
  const layout = defaultLayout();
  assert.equal(reorderSection(layout, 1, 1), layout);
  assert.equal(reorderSection(layout, -1, 2), layout);
  assert.equal(reorderSection(layout, 0, 4), layout);
  assert.equal(reorderSection(layout, 4, 0), layout);
});

test('normalizes dashboard card hidden/order settings', () => {
  const layout = normalizeLayout({
    cards: { hidden: ['light.b', 'light.b', 3, null], order: ['light.b', 'light.a'] },
  });
  assert.deepEqual(layout.cards.hidden, ['light.b']);
  assert.deepEqual(layout.cards.order, ['light.b', 'light.a']);
  assert.deepEqual(normalizeLayout(null).cards, { hidden: [], order: [] });
});

test('orders card ids and keeps unknown ids at the end', () => {
  assert.deepEqual(
    orderCardIds(['a', 'b', 'c'], ['c', 'missing', 'a']),
    ['c', 'a', 'b'],
  );
});

test('applies hidden/order settings to entities', () => {
  const entities = [
    { entityId: 'a', name: 'A' },
    { entityId: 'b', name: 'B' },
    { entityId: 'c', name: 'C' },
  ];
  const result = applyCardLayout(entities, { hidden: ['b'], order: ['c', 'a'] });
  assert.deepEqual(
    result.map((item) => item.entityId),
    ['c', 'a'],
  );

  const toggled = toggleCard(defaultLayout(), 'b', false);
  assert.deepEqual(toggled.cards.hidden, ['b']);
  assert.deepEqual(toggleCard(toggled, 'b', true).cards.hidden, []);
});

test('moves entity cards within bounds and persists the full order', () => {
  const layout = { ...defaultLayout(), cards: { hidden: [], order: [] } };
  const moved = moveCard(layout, 'b', -1, ['a', 'b', 'c']);
  assert.deepEqual(moved.cards.order, ['b', 'a', 'c']);
  assert.equal(moveCard(moved, 'b', -1, ['a', 'b', 'c']), moved);
  assert.equal(moveCard(moved, 'c', 1, ['a', 'b', 'c']), moved);
});

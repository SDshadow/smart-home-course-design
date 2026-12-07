import assert from 'node:assert/strict';
import test from 'node:test';

import {
  defaultLayout,
  moveSection,
  normalizeLayout,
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

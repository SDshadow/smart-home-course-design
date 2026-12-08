import { expect, test } from '@playwright/test';

/**
 * H7.8 dashboard card editing — hide/reorder entity cards and persist through
 * PUT /api/dashboard/layout, using the real entity list shape.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

function makeEntity(id: string, name: string, state = 'on') {
  return {
    id: Number(id.split('_')[1]),
    entityId: `light.${id}`,
    uniqueId: `light_${id}_light`,
    name,
    domain: 'light',
    key: 'light',
    state,
    attributes: { friendly_name: name, brightness_pct: 80 },
    unit: null,
    deviceClass: null,
    lastChanged: '2026-12-08T12:00:00',
    lastReported: '2026-12-08T12:00:00',
    available: true,
    device: {
      id: Number(id.split('_')[1]),
      name,
      typeKey: 'light',
      typeName: '智能灯',
      areaId: 'room_1',
      areaName: '客厅',
      online: true,
    },
  };
}

const entities = [
  makeEntity('light_1', '客厅主灯'),
  makeEntity('light_2', '客厅氛围灯', 'off'),
];

async function mockApi(page: any, saved: { layout?: any } = {}) {
  await page.addInitScript((currentUser: any) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, user);

  let layout = saved.layout || {
    version: 1,
    sections: [
      { id: 'stats', visible: true },
      { id: 'scenes', visible: true },
      { id: 'areas', visible: true },
      { id: 'automations', visible: true },
    ],
    cards: { hidden: [], order: [] },
  };

  await page.route(
    (url: URL) => url.pathname.startsWith('/api/'),
    (route: any) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') return route.fulfill({ json: user });
      if (path === '/api/devices') return route.fulfill({ json: { total: 0, items: [] } });
      if (path === '/api/notifications') return route.fulfill({ json: { items: [], unread: 0 } });
      if (path === '/api/entities') {
        return route.fulfill({ json: { total: entities.length, items: entities } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'GET') {
        return route.fulfill({ json: { data: layout, updatedAt: null } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'PUT') {
        layout = request.postDataJSON().data;
        return route.fulfill({ json: { data: layout, updatedAt: '2026-12-08T12:00:00' } });
      }
      if (path === '/api/scenes') return route.fulfill({ json: [] });
      if (path === '/api/automation') return route.fulfill({ json: [] });
      if (path === '/api/env/latest') return route.fulfill({ json: { rooms: [] } });
      return route.fulfill({ json: [] });
    },
  );

  return { get layout() { return layout; } };
}

test('hides and reorders dashboard entity cards then persists the card config', async ({ page }) => {
  const mock = await mockApi(page);

  await page.goto('/dashboard');
  await expect(page.getByTestId('entity-card-light.light_1')).toBeVisible();
  await expect(page.getByTestId('entity-card-light.light_2')).toBeVisible();

  await page.getByTestId('open-layout-editor').click();
  await expect(page.getByTestId('layout-cards-editor')).toBeVisible();
  await expect(page.getByTestId('layout-card-light.light_1')).toBeVisible();

  await page.getByTestId('layout-card-up-light.light_2').click();
  await page.getByTestId('layout-card-visible-light.light_2').uncheck();
  await page.getByTestId('save-layout').click();

  await expect(page.getByTestId('layout-editor')).toHaveCount(0);
  await expect(page.getByTestId('entity-card-light.light_2')).toHaveCount(0);
  await expect(page.getByTestId('entity-card-light.light_1')).toBeVisible();
  expect(mock.layout.cards).toEqual({
    hidden: ['light.light_2'],
    order: ['light.light_2', 'light.light_1'],
  });

  await page.getByTestId('open-layout-editor').click();
  await page.getByTestId('layout-card-visible-light.light_2').check();
  await page.getByTestId('layout-card-down-light.light_2').click();
  await page.getByTestId('save-layout').click();

  await expect(page.getByTestId('entity-card-light.light_2')).toBeVisible();
  const order = await page
    .locator('.dash-entity-grid [data-testid^="entity-card-"]')
    .evaluateAll((nodes) => nodes.map((node) => node.getAttribute('data-testid')));
  expect(order).toEqual([
    'entity-card-light.light_1',
    'entity-card-light.light_2',
  ]);
  expect(mock.layout.cards).toEqual({
    hidden: [],
    order: ['light.light_1', 'light.light_2'],
  });
});

test('saved card config is applied on the next dashboard load', async ({ page }) => {
  await mockApi(page, {
    layout: {
      version: 1,
      sections: [{ id: 'areas', visible: true }],
      cards: { hidden: ['light.light_1'], order: ['light.light_2', 'light.light_1'] },
    },
  });

  await page.goto('/dashboard');
  await expect(page.getByTestId('entity-card-light.light_2')).toBeVisible();
  await expect(page.getByTestId('entity-card-light.light_1')).toHaveCount(0);
});

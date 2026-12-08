import { expect, test } from '@playwright/test';

/**
 * H7.4 shared HA cards — API mocked in the browser with the real payload shape
 * from /api/entities, /api/integrations/mqtt/status, /api/rooms and
 * /api/dashboard/layout.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

const entities = [
  {
    id: 1,
    entityId: 'light.light_1',
    uniqueId: 'light_light_1_light',
    name: '客厅主灯',
    domain: 'light',
    key: 'light',
    state: 'on',
    attributes: { friendly_name: '客厅主灯', brightness_pct: 80 },
    unit: null,
    deviceClass: null,
    lastChanged: '2026-12-08T12:00:00',
    lastReported: '2026-12-08T12:00:00',
    device: {
      id: 1,
      name: '客厅主灯',
      typeKey: 'light',
      typeName: '智能灯',
      areaId: 1,
      areaName: '客厅',
      online: true,
    },
  },
  {
    id: 2,
    entityId: 'sensor.light_1_current_temp',
    uniqueId: 'light_light_1_current_temp',
    name: '客厅温度',
    domain: 'sensor',
    key: 'current_temp',
    state: 'unknown',
    attributes: { friendly_name: '客厅温度' },
    unit: '°C',
    deviceClass: 'temperature',
    lastChanged: '2026-12-08T12:00:00',
    lastReported: '2026-12-08T12:00:00',
    device: {
      id: 1,
      name: '客厅主灯',
      typeKey: 'light',
      typeName: '智能灯',
      areaId: 1,
      areaName: '客厅',
      online: true,
    },
  },
];

async function mockApi(page: any, state = { light: 'on' }) {
  await page.addInitScript((currentUser: any) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, user);

  await page.route(
    (url: URL) => url.pathname.startsWith('/api/'),
    (route: any) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      const method = request.method();

      if (path === '/api/auth/me') return route.fulfill({ json: user });
      if (path === '/api/devices') return route.fulfill({ json: { total: 0, items: [] } });
      if (path === '/api/notifications') return route.fulfill({ json: { items: [], unread: 0 } });
      if (path === '/api/rooms') {
        return route.fulfill({ json: [{ id: 1, name: '客厅', icon: 'room', sortOrder: 0 }] });
      }
      if (path === '/api/furniture-types') return route.fulfill({ json: [] });
      if (path === '/api/integrations/mqtt/status') {
        return route.fulfill({
          json: { enabled: true, connected: true, baseTopic: 'smart_home', published: 0, imported: 0 },
        });
      }
      if (path === '/api/entities') {
        return route.fulfill({
          json: {
            total: entities.length,
            items: entities.map((entity) =>
              entity.entityId === 'light.light_1'
                ? { ...entity, state: state.light }
                : entity,
            ),
          },
        });
      }
      if (path === '/api/entities/light.light_1/commands' && method === 'POST') {
        state.light = request.postDataJSON().service === 'turn_on' ? 'on' : 'off';
        return route.fulfill({
          json: {
            entity: { ...entities[0], state: state.light },
            command: { requestId: 'req-1', status: 'ok', error: null, retries: 0 },
          },
        });
      }
      if (path === '/api/dashboard/layout') {
        return route.fulfill({
          json: {
            data: {
              version: 1,
              sections: [
                { id: 'stats', visible: true },
                { id: 'scenes', visible: true },
                { id: 'areas', visible: true },
                { id: 'automations', visible: true },
              ],
            },
            updatedAt: null,
          },
        });
      }
      if (path === '/api/scenes') return route.fulfill({ json: [] });
      if (path === '/api/automation') return route.fulfill({ json: [] });
      if (path === '/api/env/latest') return route.fulfill({ json: { rooms: [] } });
      return route.fulfill({ json: [] });
    },
  );
}

test('entity list renders HA cards, density, rows and status tones', async ({ page }) => {
  await mockApi(page);

  await page.goto('/entities');
  await expect(page.getByRole('heading', { name: '实体', exact: true })).toBeVisible();

  const lightCard = page.getByTestId('entity-card-light.light_1');
  await expect(lightCard).toBeVisible();
  await expect(lightCard).toHaveAttribute('data-tone', 'active');
  await expect(lightCard).toContainText('客厅主灯');
  await expect(lightCard).toContainText('开');

  const unknownCard = page.getByTestId('entity-card-sensor.light_1_current_temp');
  await expect(unknownCard).toHaveAttribute('data-tone', 'unknown');
  await expect(unknownCard).toContainText('未知');

  const grid = page.locator('.entity-grid').first();
  await expect(grid).toHaveAttribute('data-density', 'comfortable');

  await page.getByTestId('density-select').selectOption('compact');
  await expect(grid).toHaveAttribute('data-density', 'compact');
  await expect(lightCard).toHaveAttribute('data-density', 'compact');
  await expect(lightCard).toHaveCSS('padding', '10px');

  await page.getByTestId('view-rows').click();
  const row = page.getByTestId('entity-row-light.light_1');
  await expect(row).toBeVisible();
  await expect(row).toHaveAttribute('data-tone', 'active');
  await expect(row).toContainText('客厅主灯');
  await expect(page.getByTestId('area-card-客厅')).toBeVisible();

  await page.getByTestId('view-cards').click();
  await expect(lightCard).toBeVisible();
});

test('dashboard uses the shared tile card and toggles state', async ({ page }) => {
  await mockApi(page);

  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { name: '概览' })).toBeVisible();

  const area = page.getByTestId('area-card-客厅');
  await expect(area).toBeVisible();
  await expect(area.locator('.dash-entity-grid')).toBeVisible();

  const tile = page.getByTestId('entity-card-light.light_1');
  await expect(tile).toBeVisible();
  await expect(tile).toHaveClass(/dash-entity/);
  await expect(tile).toHaveAttribute('data-tone', 'active');
  await expect(tile.locator('.ha-status-dot.tone-active')).toBeVisible();

  const toggle = page.getByTestId('entity-toggle-light.light_1');
  await expect(toggle).toBeEnabled();
  await toggle.click();

  await expect(tile).toHaveAttribute('data-tone', 'inactive');
  await expect(tile).toContainText('关');
});

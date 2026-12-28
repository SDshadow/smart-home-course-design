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

const device = {
  id: 1,
  name: '客厅主灯',
  typeKey: 'light',
  typeName: '智能灯',
  roomId: 1,
  roomName: '客厅',
  online: true,
  reportedAt: '2026-12-08T12:00:00',
  capabilities: {
    power: { type: 'bool', label: '开关', default: true, writable: true },
    brightness: { type: 'int', label: '亮度', unit: '%', min: 0, max: 100, default: 80, writable: true },
  },
  state: { power: true, brightness: 80 },
  entities: [
    { entityId: 'light.light_1', name: '客厅主灯', domain: 'light', state: 'on', unit: null },
    {
      entityId: 'sensor.light_1_current_temp',
      name: '当前温度',
      domain: 'sensor',
      state: 'unknown',
      unit: '°C',
    },
  ],
};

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
      if (path === '/api/devices') return route.fulfill({ json: { total: 1, items: [device] } });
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
      if (path === '/api/entities/light.light_1') {
        return route.fulfill({ json: { ...entities[0], state: state.light } });
      }
      if (path === '/api/entities/light.light_1/history') {
        return route.fulfill({ json: [] });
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

test('device center renders entity chips and opens MoreInfo', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices');
  await expect(page.getByRole('heading', { name: '设备中心' })).toBeVisible();
  await expect(page.getByTestId('device-detail-link-1')).toContainText('客厅主灯');

  const lightChip = page.getByTestId('device-entity-light.light_1');
  await expect(lightChip).toContainText('开');
  const unknownChip = page.getByTestId('device-entity-sensor.light_1_current_temp');
  await expect(unknownChip).toContainText('未知');

  await lightChip.click();
  const dialog = page.getByTestId('more-info-dialog');
  await expect(dialog).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/devices');
  await expect(dialog.locator('.ha-more-info-state strong')).toHaveText('开');
  await expect(dialog).toContainText('客厅主灯');

  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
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

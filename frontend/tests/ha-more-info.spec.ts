import { expect, test } from '@playwright/test';

/**
 * H7.5 MoreInfoDialog — browser verification with real API payload shapes for
 * /api/entities, /api/entities/{id}, /api/entities/{id}/history and commands.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

const light = {
  id: 1,
  entityId: 'light.light_1',
  uniqueId: 'light_light_1_light',
  name: '客厅主灯',
  domain: 'light',
  key: 'light',
  state: 'on',
  attributes: { friendly_name: '客厅主灯', brightness_pct: 80, color_temp_kelvin: 4000 },
  unit: null,
  deviceClass: null,
  lastChanged: '2026-12-08T12:00:00',
  lastReported: '2026-12-08T12:00:00',
  available: true,
  device: {
    id: 1,
    name: '客厅主灯',
    typeKey: 'light',
    typeName: '智能灯',
    areaId: 1,
    areaName: '客厅',
    online: true,
  },
};

const sensor = {
  id: 2,
  entityId: 'sensor.sensor_1_temperature',
  uniqueId: 'sensor_sensor_1_temperature',
  name: '客厅环境传感器 温度',
  domain: 'sensor',
  key: 'temperature',
  state: '26.4',
  attributes: { friendly_name: '客厅环境传感器 温度' },
  unit: '°C',
  deviceClass: 'temperature',
  lastChanged: '2026-12-08T12:00:00',
  lastReported: '2026-12-08T12:00:00',
  available: true,
  device: {
    id: 2,
    name: '客厅环境传感器',
    typeKey: 'sensor',
    typeName: '传感器',
    areaId: 1,
    areaName: '客厅',
    online: true,
  },
};

const history = {
  'light.light_1': [
    { state: 'on', attributes: {}, source: 'command', ts: '2026-12-08T11:00:00' },
    { state: 'off', attributes: {}, source: 'command', ts: '2026-12-08T11:30:00' },
    { state: 'on', attributes: {}, source: 'command', ts: '2026-12-08T12:00:00' },
  ],
  'sensor.sensor_1_temperature': [
    { state: '26.1', attributes: {}, source: 'device', ts: '2026-12-08T11:00:00' },
    { state: '26.6', attributes: {}, source: 'device', ts: '2026-12-08T11:20:00' },
    { state: '26.4', attributes: {}, source: 'device', ts: '2026-12-08T12:00:00' },
  ],
};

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
  },
  state: { power: true },
  entities: [
    { entityId: 'light.light_1', name: '客厅主灯', domain: 'light', state: 'on', unit: null },
    {
      entityId: 'sensor.sensor_1_temperature',
      name: '客厅环境传感器 温度',
      domain: 'sensor',
      state: '26.4',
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
      if (path === '/api/devices') {
        return route.fulfill({
          json: {
            total: 1,
            items: [
              {
                ...device,
                entities: device.entities.map((item) =>
                  item.entityId === 'light.light_1'
                    ? { ...item, state: state.light }
                    : item,
                ),
              },
            ],
          },
        });
      }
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
            total: 2,
            items: [
              { ...light, state: state.light },
              sensor,
            ],
          },
        });
      }
      if (path === '/api/entities/light.light_1') {
        return route.fulfill({ json: { ...light, state: state.light } });
      }
      if (path === '/api/entities/sensor.sensor_1_temperature') {
        return route.fulfill({ json: sensor });
      }
      if (path.endsWith('/history')) {
        const id = decodeURIComponent(path.split('/')[3]);
        return route.fulfill({ json: history[id as keyof typeof history] || [] });
      }
      if (path === '/api/entities/light.light_1/commands' && method === 'POST') {
        state.light = request.postDataJSON().service === 'turn_on' ? 'on' : 'off';
        return route.fulfill({
          json: {
            entity: { ...light, state: state.light },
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

test('device center entity chip opens MoreInfo without navigating; overlay, ESC and quick actions work', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices');
  const chip = page.getByTestId('device-entity-light.light_1');
  await expect(chip).toBeVisible();

  await chip.click();
  const dialog = page.getByTestId('more-info-dialog');
  await expect(dialog).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/devices');
  await expect(dialog).toContainText('客厅主灯');
  await expect(dialog).toContainText('light.light_1');
  await expect(dialog.locator('.ha-more-info-state strong')).toHaveText('开');
  await expect(page.getByTestId('more-info-attributes')).toContainText('亮度（%）');
  await expect(page.getByTestId('more-info-attributes')).toContainText('80');
  await expect(dialog.getByTestId('more-info-service')).toBeVisible();

  await dialog.locator('.switch').first().click();
  await expect(dialog.locator('.ha-more-info-state strong')).toHaveText('关');
  await expect(chip).toContainText('关');

  await page.getByTestId('more-info-overlay').click({ position: { x: 8, y: 8 } });
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);

  await chip.click();
  await expect(page.getByTestId('more-info-dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);
});

test('MoreInfo shows the numeric history curve for sensors', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices');
  await page.getByTestId('device-entity-sensor.sensor_1_temperature').click();

  const dialog = page.getByTestId('more-info-dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('.ha-more-info-state strong')).toHaveText('26.4°C');
  await expect(dialog.locator('.sparkline svg')).toBeVisible();
  await expect(dialog).toContainText('该实体为只读传感器，没有可控服务。');

  await page.getByTestId('more-info-close').click();
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);
});

test('dashboard tile opens the same dialog without leaving the page', async ({ page }) => {
  await mockApi(page);

  await page.goto('/dashboard');
  await page.getByTestId('entity-card-light.light_1').click();

  const dialog = page.getByTestId('more-info-dialog');
  await expect(dialog).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/dashboard');
  await expect(dialog).toContainText('快捷动作');
  await expect(dialog).toContainText('暂无足够的数值历史');

  await page.keyboard.press('Escape');
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);
});

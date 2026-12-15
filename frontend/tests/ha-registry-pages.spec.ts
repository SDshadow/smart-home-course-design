import { expect, test } from '@playwright/test';

/**
 * H7.6 registry pages — /api/config/{areas,devices,entities} + /api/states
 * mocked with the shapes produced by the backend.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

const areas = [
  {
    id: 'room_1',
    area_id: 'room_1',
    name: '客厅',
    icon: 'room',
    floor_id: null,
    aliases: [],
    labels: [],
    picture: null,
  },
];

const devices = [
  {
    id: '1',
    name: '客厅主灯',
    name_by_user: null,
    area_id: 'room_1',
    area_name: '客厅',
    platform: 'demo',
    type_key: 'light',
    manufacturer: null,
    model: '智能灯',
    model_id: 'light',
    sw_version: null,
    hw_version: null,
    identifiers: [['light', 'light-1']],
    connections: [],
    via_device_id: null,
    disabled_by: null,
    hidden_by: null,
    entry_type: null,
    config_entries: [],
    online: true,
    object_id: 'light-1',
  },
];

const registryEntities = [
  {
    id: 'light.light_1',
    entity_id: 'light.light_1',
    unique_id: 'light_light_1_light',
    name: '客厅主灯',
    original_name: '客厅主灯',
    domain: 'light',
    key: 'light',
    platform: 'demo',
    device_id: '1',
    area_id: 'room_1',
    area_name: '客厅',
    entity_category: null,
    disabled_by: null,
    hidden_by: null,
    unit_of_measurement: null,
    device_class: null,
    original_device_class: null,
    state_class: null,
    available: true,
  },
];

const states = [
  {
    entity_id: 'light.light_1',
    state: 'on',
    attributes: { friendly_name: '客厅主灯', brightness_pct: 80, color_temp_kelvin: 4000 },
    last_changed: '2026-12-08T12:00:00',
    last_reported: '2026-12-08T12:00:00',
    context: { id: 'ctx-1', parent_id: null, user_id: null },
  },
];

const cardEntity = {
  id: 1,
  entityId: 'light.light_1',
  uniqueId: 'light_light_1_light',
  name: '客厅主灯',
  domain: 'light',
  key: 'light',
  state: 'on',
  attributes: states[0].attributes,
  unit: null,
  deviceClass: null,
  lastChanged: states[0].last_changed,
  lastReported: states[0].last_reported,
  available: true,
  topics: {
    state: 'smart_home/light.light_1/state',
    command: 'smart_home/light.light_1/set',
    config: 'smart_home/light.light_1/config',
  },
  device: {
    id: 1,
    name: '客厅主灯',
    typeKey: 'light',
    typeName: '智能灯',
    areaId: 'room_1',
    areaName: '客厅',
    online: true,
  },
};

async function mockApi(page: any) {
  await page.addInitScript((currentUser: any) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, user);

  await page.route(
    (url: URL) => url.pathname.startsWith('/api/'),
    (route: any) => {
      const request = route.request();
      const parsed = new URL(request.url());
      const path = parsed.pathname;

      if (path === '/api/auth/me') return route.fulfill({ json: user });
      if (path === '/api/devices') return route.fulfill({ json: { total: 0, items: [] } });
      if (path === '/api/notifications') return route.fulfill({ json: { items: [], unread: 0 } });
      if (path === '/api/rooms') return route.fulfill({ json: [{ id: 1, name: '客厅' }] });
      if (path === '/api/furniture-types') return route.fulfill({ json: [] });
      if (path === '/api/config/areas') return route.fulfill({ json: areas });
      if (path === '/api/config/devices') return route.fulfill({ json: devices });
      if (path === '/api/config/entities') {
        const deviceId = parsed.searchParams.get('device_id');
        return route.fulfill({
          json: deviceId ? registryEntities.filter((item) => item.device_id === deviceId) : registryEntities,
        });
      }
      if (path === '/api/states') return route.fulfill({ json: states });
      if (path === '/api/integrations/mqtt/status') {
        return route.fulfill({ json: { enabled: true, connected: true, host: 'mqtt', port: 1883 } });
      }
      if (path === '/api/entities') {
        return route.fulfill({ json: { total: 1, items: [cardEntity] } });
      }
      if (path === '/api/entities/light.light_1') return route.fulfill({ json: cardEntity });
      if (path === '/api/entities/light.light_1/history') {
        return route.fulfill({
          json: [
            { state: 'off', attributes: {}, source: 'command', ts: '2026-12-08T11:00:00' },
            { state: 'on', attributes: {}, source: 'command', ts: '2026-12-08T12:00:00' },
          ],
        });
      }
      if (path === '/api/entities/light.light_1/statistics') {
        return route.fulfill({
          json: { entityId: 'light.light_1', unit: null, numeric: false, bucketMinutes: 5, stats: null, points: [] },
        });
      }
      return route.fulfill({ json: [] });
    },
  );
}

test('merged area/entity page aggregates devices and entities and opens MoreInfo', async ({ page }) => {
  await mockApi(page);

  await page.goto('/entities');
  await expect(page.getByRole('heading', { name: '实体', exact: true })).toBeVisible();

  const area = page.getByTestId('area-card-客厅');
  await expect(area).toBeVisible();
  await expect(area).toContainText('客厅主灯');
  await expect(area).toContainText('1 台设备');
  await expect(area).toContainText('1 个运行中实体');

  const deviceChip = page.getByTestId('area-device-1');
  await expect(deviceChip).toHaveAttribute('href', '/devices/1');

  await page.getByTestId('entity-card-light.light_1').click();
  const dialog = page.getByTestId('more-info-dialog');
  await expect(dialog).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/entities');
  await expect(dialog.locator('.ha-more-info-state strong')).toHaveText('开');

  await page.keyboard.press('Escape');
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);

  await page.goto('/areas');
  await expect(page).toHaveURL(/\/entities$/);
  await expect(page.getByTestId('area-card-客厅')).toBeVisible();
});

test('device chip navigates to device detail with registry metadata and entities', async ({ page }) => {
  await mockApi(page);

  await page.goto('/entities');
  await page.getByTestId('area-device-1').click();

  await expect(page).toHaveURL(/\/devices\/1$/);
  await expect(page.getByRole('heading', { name: '客厅主灯' })).toBeVisible();
  const info = page.getByTestId('device-info');
  await expect(info).toContainText('demo');
  await expect(info).toContainText('智能灯');
  await expect(info).toContainText('light:light-1');

  await page.getByTestId('entity-card-light.light_1').click();
  await expect(page.getByTestId('more-info-dialog')).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/devices/1');

  await page.getByTestId('more-info-close').click();
  await expect(page.getByTestId('more-info-dialog')).toHaveCount(0);
});

test('entity detail reuses the shared MoreInfo controls and attributes', async ({ page }) => {
  await mockApi(page);

  await page.goto('/entities/light.light_1');
  await expect(page.getByRole('heading', { name: '客厅主灯' })).toBeVisible();

  const attributes = page.getByTestId('more-info-attributes');
  await expect(attributes).toBeVisible();
  await expect(attributes).toContainText('亮度（%）');
  await expect(attributes).toContainText('80');

  await expect(page.locator('.cap-list .switch').first()).toBeVisible();
  await expect(page.locator('.cap-list input[type="range"]').first()).toBeVisible();
});

test('unknown device shows a friendly empty state', async ({ page }) => {
  await mockApi(page);
  await page.goto('/devices/999');
  await expect(page.getByText('设备不存在或已被删除')).toBeVisible();
});

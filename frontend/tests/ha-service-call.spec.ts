import { expect, test } from '@playwright/test';

/**
 * H7.7 Service Call dialog — mocks /api/services (registry shape) and
 * /api/services/{domain}/{service} responses from FastAPI.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

const entity = {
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

const services = [
  {
    domain: 'light',
    name: '灯光',
    services: {
      turn_on: {
        name: '打开',
        description: '打开灯光',
        fields: {},
        target: { entity: { domain: ['light'] } },
      },
      set_brightness: {
        name: '设置亮度',
        description: '调整灯光亮度百分比',
        fields: {
          brightness_pct: {
            name: '亮度',
            required: true,
            selector: { number: { min: 0, max: 100, step: 1, unit: '%', mode: 'slider' } },
          },
        },
        target: { entity: { domain: ['light'] } },
      },
      set_color_temp: {
        name: '设置色温',
        description: '调整灯光色温',
        fields: {
          color_temp_kelvin: {
            name: '色温',
            required: true,
            selector: { number: { min: 2700, max: 6500, step: 100, unit: 'K' } },
          },
        },
        target: { entity: { domain: ['light'] } },
      },
    },
  },
  {
    domain: 'switch',
    name: '开关',
    services: {
      turn_on: { name: '打开', description: '', fields: {}, target: {} },
      turn_off: { name: '关闭', description: '', fields: {}, target: {} },
    },
  },
];

const registryDevice = {
  id: '1',
  name: '客厅主灯',
  area_id: 'room_1',
  area_name: '客厅',
  platform: 'demo',
  type_key: 'light',
  model: '智能灯',
  model_id: 'light',
  manufacturer: null,
  identifiers: [['light', 'light-1']],
  online: true,
  object_id: 'light-1',
};

const registryEntity = {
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
};

async function mockApi(page: any, options: { failColorTemp?: boolean; requests?: any[] } = {}) {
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
      if (path === '/api/rooms') return route.fulfill({ json: [{ id: 1, name: '客厅' }] });
      if (path === '/api/furniture-types') return route.fulfill({ json: [] });
      if (path === '/api/entities') {
        return route.fulfill({ json: { total: 1, items: [entity] } });
      }
      if (path === '/api/entities/light.light_1') return route.fulfill({ json: entity });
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
      if (path === '/api/config/devices') return route.fulfill({ json: [registryDevice] });
      if (path === '/api/config/entities') return route.fulfill({ json: [registryEntity] });
      if (path === '/api/states') {
        return route.fulfill({
          json: [
            {
              entity_id: 'light.light_1',
              state: 'on',
              attributes: entity.attributes,
              last_changed: entity.lastChanged,
              last_reported: entity.lastReported,
              context: { id: 'ctx-1', parent_id: null, user_id: null },
            },
          ],
        });
      }
      if (path === '/api/integrations/mqtt/status') {
        return route.fulfill({ json: { enabled: true, connected: true, host: 'mqtt', port: 1883 } });
      }
      if (path === '/api/services') return route.fulfill({ json: services });
      if (path.startsWith('/api/services/') && method === 'POST') {
        const body = request.postDataJSON();
        options.requests?.push({ path, body });
        if (options.failColorTemp && path.endsWith('/set_color_temp')) {
          return route.fulfill({
            status: 422,
            json: { detail: '缺少 color_temp 参数', code: 'validation_error' },
          });
        }
        return route.fulfill({
          json: {
            domain: 'light',
            service: path.split('/').pop(),
            success: true,
            count: 1,
            changed: [{ ...entity, state: 'on' }],
            results: [
              {
                entityId: 'light.light_1',
                status: 'ok',
                error: null,
                commandId: 9,
                requestId: 'req-1',
                capability: 'brightness',
                value: body.data?.brightness_pct ?? 4000,
              },
            ],
          },
        });
      }
      return route.fulfill({ json: [] });
    },
  );
}

test('card service trigger renders schema fields and executes a service call', async ({ page }) => {
  const requests: any[] = [];
  await mockApi(page, { requests });

  await page.goto('/devices/1');
  await page.getByTestId('service-call-light.light_1').click();

  const dialog = page.getByTestId('service-call-dialog');
  await expect(dialog).toBeVisible();
  await expect(page.getByTestId('service-domain')).toHaveValue('light');

  await page.getByTestId('service-name').selectOption('set_brightness');
  const field = page.getByTestId('service-field-brightness_pct');
  await expect(field).toHaveAttribute('type', 'number');
  await expect(field).toHaveAttribute('min', '0');
  await expect(field).toHaveAttribute('max', '100');

  await field.fill('40');
  await page.getByTestId('service-submit').click();

  await expect(page.getByTestId('service-status')).toHaveAttribute('data-status', 'success');
  await expect(page.getByTestId('service-status')).toContainText('已更新 1 个实体');
  await expect(page.getByTestId('service-results')).toContainText('light.light_1');
  await expect(page.getByTestId('service-results')).toContainText('成功');

  expect(requests).toHaveLength(1);
  expect(requests[0].path).toBe('/api/services/light/set_brightness');
  expect(requests[0].body).toEqual({
    target: { entity_id: ['light.light_1'] },
    data: { brightness_pct: 40 },
  });

  await page.getByTestId('service-call-close').click();
  await expect(page.getByTestId('service-call-dialog')).toHaveCount(0);
});

test('service call errors are shown without closing the dialog', async ({ page }) => {
  await mockApi(page, { failColorTemp: true });

  await page.goto('/devices/1');
  await page.getByTestId('service-call-light.light_1').click();
  await page.getByTestId('service-name').selectOption('set_color_temp');
  await page.getByTestId('service-field-color_temp_kelvin').fill('4000');
  await page.getByTestId('service-submit').click();

  await expect(page.getByTestId('service-status')).toHaveAttribute('data-status', 'error');
  await expect(page.getByTestId('service-status')).toContainText('缺少 color_temp 参数');
  await expect(page.getByTestId('service-call-dialog')).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(page.getByTestId('service-call-dialog')).toHaveCount(0);
});

test('device target can be selected and submitted', async ({ page }) => {
  const requests: any[] = [];
  await mockApi(page, { requests });

  await page.goto('/devices/1');
  await page.getByTestId('service-call-light.light_1').click();
  await page.getByTestId('service-target-type').selectOption('device');
  await expect(page.getByTestId('service-target')).toHaveValue('1');
  await page.getByTestId('service-name').selectOption('turn_on');
  await page.getByTestId('service-submit').click();

  await expect(page.getByTestId('service-status')).toHaveAttribute('data-status', 'success');
  expect(requests[0].body.target).toEqual({ device_id: ['1'] });
});

test('device entity MoreInfo opens the same service dialog', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices/1');
  await page.getByTestId('entity-card-light.light_1').click();
  await expect(page.getByTestId('more-info-dialog')).toBeVisible();
  await page.getByTestId('more-info-service').click();

  const dialog = page.getByTestId('service-call-dialog');
  await expect(dialog).toBeVisible();
  await expect(page.getByTestId('service-domain')).toHaveValue('light');
  await expect(page.getByTestId('service-target')).toHaveValue('light.light_1');

  await page.getByTestId('service-call-close').click();
  await expect(page.getByTestId('service-call-dialog')).toHaveCount(0);
});

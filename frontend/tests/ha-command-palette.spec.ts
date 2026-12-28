import { expect, test } from '@playwright/test';

/**
 * H7.8 command palette — Ctrl/Cmd+K searches Chinese pages and entities and
 * Enter navigates, using real /api/entities list/detail shapes.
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
  attributes: { friendly_name: '客厅主灯', brightness_pct: 80 },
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

async function mockApi(page: any) {
  await page.addInitScript((currentUser: any) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, user);

  await page.route(
    (url: URL) => url.pathname.startsWith('/api/'),
    (route: any) => {
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/auth/me') return route.fulfill({ json: user });
      if (path === '/api/devices') return route.fulfill({ json: { total: 0, items: [] } });
      if (path === '/api/notifications') return route.fulfill({ json: { items: [], unread: 0 } });
      if (path === '/api/rooms') return route.fulfill({ json: [{ id: 1, name: '客厅' }] });
      if (path === '/api/furniture-types') return route.fulfill({ json: [] });
      if (path === '/api/entities') return route.fulfill({ json: { total: 1, items: [entity] } });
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
      if (path === '/api/config/devices') {
        return route.fulfill({
          json: [
            {
              id: '1',
              name: '客厅主灯',
              area_id: 'room_1',
              area_name: '客厅',
              platform: 'demo',
              type_key: 'light',
              model: '智能灯',
              model_id: 'light',
              identifiers: [['light', 'light-1']],
              online: true,
              object_id: 'light-1',
            },
          ],
        });
      }
      if (path === '/api/config/entities') {
        return route.fulfill({
          json: [
            {
              id: 'light.light_1',
              entity_id: 'light.light_1',
              unique_id: 'light_light_1_light',
              name: '客厅主灯',
              domain: 'light',
              key: 'light',
              platform: 'demo',
              device_id: '1',
              area_id: 'room_1',
              area_name: '客厅',
              available: true,
            },
          ],
        });
      }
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
              cards: { hidden: [], order: [] },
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

test('Ctrl+K searches pages and entities and navigates on Enter', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices');
  await expect(page.getByRole('heading', { name: '设备中心' })).toBeVisible();
  await expect(page.getByTestId('nl-input')).toBeVisible();
  await page.keyboard.press('Control+K');

  const palette = page.getByTestId('command-palette');
  await expect(palette).toBeVisible();
  await expect(page.getByTestId('command-input')).toBeFocused();

  await page.getByTestId('command-input').fill('概览');
  await expect(page.getByTestId('command-item-page-/dashboard')).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole('heading', { name: '概览' })).toBeVisible();

  await page.keyboard.press('Control+K');
  await page.getByTestId('command-input').fill('客厅主灯');
  const entityItem = page.getByTestId('command-item-entity-light.light_1');
  await expect(entityItem).toBeVisible();
  await expect(entityItem).toContainText('客厅主灯');
  await page.keyboard.press('Enter');

  await expect(page).toHaveURL(/\/devices\/1$/);
  await expect(page.getByRole('heading', { name: '客厅主灯' })).toBeVisible();
});

test('ArrowDown changes the active result and Escape closes the palette', async ({ page }) => {
  await mockApi(page);

  await page.goto('/devices');
  await expect(page.getByRole('heading', { name: '设备中心' })).toBeVisible();
  await expect(page.getByTestId('nl-input')).toBeVisible();
  await page.keyboard.press('Control+K');
  await expect(page.getByTestId('command-palette')).toBeVisible();

  const first = page.getByTestId('command-item-page-/view3d');
  await expect(first).toHaveClass(/active/);
  await page.keyboard.press('ArrowDown');
  await expect(first).not.toHaveClass(/active/);

  await page.keyboard.press('Escape');
  await expect(page.getByTestId('command-palette')).toHaveCount(0);
});

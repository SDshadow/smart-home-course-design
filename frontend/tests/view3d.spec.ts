import { expect, test } from '@playwright/test';

const objects = [
  { id: 'w1', type: 'wall', start: [0, 0], end: [700, 0], depth: 15 },
  { id: 'w2', type: 'wall', start: [700, 0], end: [700, 500], depth: 15 },
  { id: 'w3', type: 'wall', start: [700, 500], end: [0, 500], depth: 15 },
  { id: 'w4', type: 'wall', start: [0, 500], end: [0, 0], depth: 15 },
  {
    id: 'sofa-1',
    type: 'furniture',
    subType: 'sofa',
    name: '沙发',
    x: 200,
    y: 320,
    width: 200,
    height: 90,
    depth: 80,
    rotation: 0,
    color: '#8a8178',
    roomId: 1,
  },
  {
    id: 'light-1',
    type: 'furniture',
    subType: 'light',
    name: '客厅主灯',
    x: 350,
    y: 240,
    width: 55,
    height: 55,
    depth: 18,
    rotation: 0,
    color: '#fde68a',
    roomId: 1,
  },
];

const devices = [
  {
    id: 1,
    objectId: 'light-1',
    name: '客厅主灯',
    typeKey: 'light',
    typeName: '智能灯',
    roomId: 1,
    roomName: '客厅',
    online: true,
    state: { power: false, brightness: 80, color_temp: 4000, status: 'off' },
    capabilities: {
      power: { type: 'bool', label: '开关', writable: true, default: false },
      brightness: { type: 'int', label: '亮度', min: 0, max: 100, unit: '%', writable: true },
      color_temp: { type: 'int', label: '色温', min: 2700, max: 6500, unit: 'K', writable: true },
      status: { type: 'string', label: '状态', writable: false },
    },
  },
];

test('3D panorama is read-only, filters rooms and controls devices', async ({ page }) => {
  test.setTimeout(90_000);
  let commandBody = null;
  let floorplanPut = false;

  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem(
      'smarthome_user',
      JSON.stringify({ username: 'admin', role: 'admin', homeId: 1 }),
    );
  });

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    async (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      const method = request.method();

      if (path === '/api/auth/me') {
        return route.fulfill({
          json: { username: 'admin', role: 'admin', homeId: 1, permissions: ['admin', 'control'] },
        });
      }
      if (path === '/api/rooms') {
        return route.fulfill({ json: [{ id: 1, name: '客厅', icon: 'room', sortOrder: 0 }] });
      }
      if (path === '/api/floorplan' && method === 'GET') {
        return route.fulfill({ json: { revision: 3, data: { version: 1, objects } } });
      }
      if (path === '/api/floorplan' && method === 'PUT') {
        floorplanPut = true;
        return route.fulfill({ json: { revision: 4 } });
      }
      if (path === '/api/devices' && method === 'GET') {
        return route.fulfill({ json: { items: devices, total: devices.length } });
      }
      if (path === '/api/devices/1/commands' && method === 'POST') {
        commandBody = request.postDataJSON();
        return route.fulfill({
          json: {
            status: 'ok',
            state: { power: true, brightness: 80, color_temp: 4000, status: 'on' },
          },
        });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({
          json: {
            rooms: [
              {
                roomId: 1,
                roomName: '客厅',
                temperature: 26.5,
                humidity: 61.2,
                illuminance: 650,
                occupancy: true,
              },
            ],
            outdoorTemp: 33,
          },
        });
      }
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/view3d');
  await expect(page.getByTestId('view3d-page')).toBeVisible();
  await expect(page.getByTestId('hero-date')).toContainText('年');
  await expect(page.getByTestId('hero-time')).toContainText(':');
  await expect(page.getByTestId('hero-weather')).toContainText('晴热');
  await expect(page.getByTestId('hero-weather')).toContainText('室外 33°C');
  await expect(page.getByTestId('hero-humidity')).toContainText('61%');
  const canvas = page.getByTestId('view3d-canvas').locator('canvas');
  await expect(canvas).toBeVisible();
  await expect
    .poll(() => canvas.evaluate((element: HTMLCanvasElement) => element.width), {
      timeout: 15000,
    })
    .toBeGreaterThan(300);

  const box = await canvas.boundingBox();
  if (!box) throw new Error('Canvas 2D not rendered');
  const center = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  await page.mouse.move(center.x, center.y);
  await expect(page.getByTestId('room-tooltip')).toContainText('客厅');
  await expect(page.getByTestId('room-floor-label')).toContainText('石木地板');
  await page.mouse.click(center.x, center.y);
  await expect(page.getByTestId('view3d-room-title')).toHaveText('客厅');
  await expect(page.getByTestId('view3d-device-1')).toBeVisible();
  await page.getByTestId('view3d-room-clear').click();
  await expect(page.getByTestId('view3d-room-title')).toHaveText('设备');

  await page.getByTestId('view3d-device-1').click();
  await expect(page.getByTestId('device-quick-menu')).toBeVisible();
  await page.getByTestId('device-quick-power').click();

  await expect.poll(() => commandBody).not.toBeNull();
  expect(commandBody).toMatchObject({ capability: 'power', value: true });
  expect(floorplanPut).toBe(false);
});




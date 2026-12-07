import { expect, test } from '@playwright/test';

/**
 * H6.5 natural-language safety flow — the API is mocked with the real response
 * shape so the test exercises the confirmation UI without the FastAPI backend.
 */

const parsed = {
  source: 'keyword',
  intent: { room: null, type: 'light', capability: 'power', value: false },
  hassIntent: { name: 'HassTurnOff', service: 'homeassistant.turn_off' },
  needsConfirmation: true,
};

async function mockBase(page) {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({
          json: {
            username: 'admin',
            role: 'admin',
            homeId: 1,
            permissions: ['view', 'control', 'edit', 'admin'],
          },
        });
      }
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      if (path === '/api/devices') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({ json: { rooms: [], outdoorTemp: 20 } });
      }
      if (path === '/api/furniture-types' || path === '/api/rooms') {
        return route.fulfill({ json: [] });
      }
      return route.fulfill({ json: {} });
    },
  );
}

test('dangerous command requires a bound token before executing', async ({ page }) => {
  await mockBase(page);
  const token = 'signed-confirmation-token';
  const requests = [];

  await page.route('**/api/nl/execute', (route) => {
    const body = route.request().postDataJSON();
    requests.push(body);

    if (body.confirm && body.confirmToken === token) {
      return route.fulfill({
        json: {
          ok: true,
          confirmed: true,
          parsed,
          results: [
            { deviceId: 2, deviceName: '客厅主灯', status: 'ok', error: null, state: {} },
            { deviceId: 5, deviceName: '主卧灯', status: 'ok', error: null, state: {} },
          ],
          devices: [],
        },
      });
    }
    if (body.confirm) {
      return route.fulfill({
        status: 422,
        json: { detail: '确认令牌无效或已过期，请重新发起指令' },
      });
    }
    return route.fulfill({
      json: {
        requiresConfirmation: true,
        dangerous: true,
        dangerousReasons: ['global'],
        confirmationToken: token,
        confirmationExpiresAt: '2026-12-07T12:02:00+00:00',
        targets: [
          { deviceId: 2, deviceName: '客厅主灯', roomName: '客厅', typeKey: 'light' },
          { deviceId: 5, deviceName: '主卧灯', roomName: '主卧', typeKey: 'light' },
        ],
        parsed,
        message: '该指令会控制多个设备或涉及高危设备，请确认目标后执行',
        results: [],
      },
    });
  });

  await page.goto('/devices');
  await expect(page.getByTestId('nl-bar')).toBeVisible();

  await page.getByTestId('nl-input').fill('关闭所有灯');
  await page.getByTestId('nl-submit').click();

  await expect(page.getByTestId('nl-confirm-panel')).toBeVisible();
  await expect(page.getByText('全局 / 多设备指令')).toBeVisible();
  await expect(page.getByTestId('nl-targets')).toContainText('客厅主灯（客厅）');
  await expect(page.getByTestId('nl-targets')).toContainText('主卧灯（主卧）');
  expect(requests[0].confirm).toBe(false);
  expect(requests[0].confirmToken).toBeUndefined();

  // Editing the utterance invalidates the token, so the confirmation panel resets.
  await page.getByTestId('nl-input').fill('关闭所有灯具');
  await expect(page.getByTestId('nl-confirm-panel')).toHaveCount(0);
  await page.getByTestId('nl-input').fill('关闭所有灯');

  await page.getByTestId('nl-submit').click();
  await expect(page.getByTestId('nl-confirm-panel')).toBeVisible();
  await page.getByTestId('nl-confirm').click();

  await expect(page.getByText('已执行 2 个设备')).toBeVisible();
  await expect(page.getByText('已确认')).toBeVisible();
  const confirmed = requests.at(-1);
  expect(confirmed.confirm).toBe(true);
  expect(confirmed.confirmToken).toBe(token);
});

test('whitelist rejection is surfaced without executing', async ({ page }) => {
  await mockBase(page);

  await page.route('**/api/nl/execute', (route) => {
    const body = route.request().postDataJSON();
    if (body.text !== '把客厅空调调到26度') {
      throw new Error(`unexpected command: ${body.text}`);
    }
    return route.fulfill({
      json: {
        ok: false,
        blockedByWhitelist: true,
        blocked: [{ deviceId: 1, deviceName: '客厅空调', typeKey: 'ac' }],
        parsed: {
          source: 'keyword',
          intent: { room: '客厅', type: 'ac', capability: 'target_temp', value: 26 },
        },
        resolution: { source: 'filter', requiresDisambiguation: false },
        message: '该指令涉及未授权的设备类型：ac。请先在 ASSIST_ALLOWED_TYPES 白名单中启用后再试。',
        results: [],
      },
    });
  });

  await page.goto('/devices');
  await page.getByTestId('nl-input').fill('把客厅空调调到26度');
  await page.getByTestId('nl-submit').click();

  await expect(page.getByTestId('nl-blocked')).toBeVisible();
  await expect(page.getByTestId('nl-blocked')).toContainText('客厅空调（空调）');
  await expect(page.getByText('该指令涉及未授权的设备类型：ac。')).toBeVisible();
  await expect(page.getByTestId('nl-confirm-panel')).toHaveCount(0);
  await expect(page.getByText(/已执行/)).toHaveCount(0);
});

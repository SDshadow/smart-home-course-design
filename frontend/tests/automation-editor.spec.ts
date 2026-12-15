import { expect, test } from '@playwright/test';

/**
 * Visual automation editor — runs against the Vite dev server with the API
 * mocked in the browser, so it does not need the FastAPI backend.
 */

const entities = [
  { entityId: 'light.light_1', name: '客厅主灯', domain: 'light' },
  { entityId: 'binary_sensor.sensor_1_occupancy', name: '客厅人体', domain: 'binary_sensor' },
  { entityId: 'sensor.ac_1_current_temp', name: '空调温度', domain: 'sensor' },
];

test('builds an automation payload with the visual form', async ({ page }) => {
  let created = null;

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
      const url = new URL(request.url());
      const path = url.pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({
          json: { username: 'admin', role: 'admin', homeId: 1 },
        });
      }
      if (path === '/api/automation' && request.method() === 'GET') {
        return route.fulfill({ json: [] });
      }
      if (path === '/api/automation' && request.method() === 'POST') {
        created = request.postDataJSON();
        return route.fulfill({
          status: 201,
          json: {
            id: 999,
            key: created.key,
            enabled: true,
            mode: 'single',
            lastTriggered: null,
            ...created,
          },
        });
      }
      if (path === '/api/entities') {
        return route.fulfill({ json: { total: entities.length, items: entities } });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/automations');
  await expect(page).toHaveURL(/\/linkage\?tab=automations$/);
  await expect(page.getByRole('heading', { name: '智能联动' })).toBeVisible();
  await expect(page.getByTestId('linkage-tab-automations')).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByRole('heading', { name: '自动化' })).toBeVisible();

  await page.getByRole('button', { name: /新增自动化/ }).click();
  await expect(page.getByTestId('automation-editor')).toBeVisible();

  await page.getByTestId('automation-name').fill('夜间关灯');
  await page.getByTestId('automation-description').fill('每天 23:00 关闭客厅主灯');

  await page.getByTestId('trigger-platform').selectOption('time');
  await page.getByTestId('trigger-at').fill('23:00');

  await page.getByTestId('add-condition').click();
  await page.getByTestId('condition-entity-0').fill('binary_sensor.sensor_1_occupancy');
  await page.getByTestId('condition-state-0').fill('on');

  await page.getByTestId('action-service-0').fill('turn_off');
  await page.getByTestId('action-entities-0').fill('light.light_1');

  await page.getByTestId('save-automation').click();

  await expect.poll(() => created).not.toBeNull();
  expect(created.name).toBe('夜间关灯');
  expect(created.description).toBe('每天 23:00 关闭客厅主灯');
  expect(created.trigger).toEqual({ platform: 'time', at: '23:00:00' });
  expect(created.conditions).toEqual([
    { condition: 'state', entity_id: 'binary_sensor.sensor_1_occupancy', state: 'on' },
  ]);
  expect(created.actions).toEqual([
    { service: 'turn_off', target: { entity_id: 'light.light_1' } },
  ]);
});

test('shows validation errors for incomplete visual forms', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });
  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => route.fulfill({ json: [] }),
  );

  await page.goto('/automations');
  await page.getByRole('button', { name: /新增自动化/ }).click();
  await page.getByTestId('save-automation').click();

  const errors = page.getByTestId('automation-errors');
  await expect(errors).toContainText('请填写自动化名称');
  await expect(errors).toContainText('请填写实体 ID');
});

test('shows run history, retry markers and retry policy', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  const automation = {
    id: 1,
    key: 'evening_curtains',
    name: '傍晚自动合帘',
    description: '每天 19:00 合上窗帘',
    enabled: true,
    mode: 'single',
    trigger: { platform: 'time', at: '19:00:00' },
    conditions: [],
    actions: [{ service: 'close_cover', target: { entity_id: 'cover.curtain_1' } }],
    lastTriggered: '2026-12-07T11:00:00',
  };

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const path = urlPath(route);
      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/automation') {
        return route.fulfill({ json: [automation] });
      }
      if (path === '/api/automation/status') {
        return route.fulfill({
          json: { retry: { enabled: true, maxRetries: 2, delaySeconds: 1 } },
        });
      }
      if (path === '/api/automation/1/runs') {
        return route.fulfill({
          json: [
            {
              id: 12,
              status: 'ok',
              trigger: {},
              startedAt: '2026-12-07T11:00:00',
              finishedAt: '2026-12-07T11:00:01.5',
              trace: [
                {
                  step: 1,
                  action: 'service',
                  service: 'close_cover',
                  entityId: 'cover.curtain_1',
                  status: 'failed',
                },
                {
                  step: 2,
                  action: 'retry',
                  attempt: 1,
                  maxRetries: 2,
                  delay: 1,
                  status: 'retrying',
                  message: '第 1 次执行失败，1s 后重试',
                },
                {
                  step: 3,
                  action: 'service',
                  service: 'close_cover',
                  entityId: 'cover.curtain_1',
                  status: 'ok',
                },
              ],
            },
            {
              id: 11,
              status: 'failed',
              trigger: {},
              startedAt: '2026-12-07T10:00:00',
              finishedAt: '2026-12-07T10:00:00.5',
              trace: [],
            },
          ],
        });
      }
      if (path === '/api/entities') {
        return route.fulfill({ json: [] });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/automations');
  await expect(page.getByTestId('retry-policy')).toContainText('最多 2 次');

  await page.getByRole('button', { name: /历史/ }).click();
  await expect(page.getByTestId('run-history-12')).toContainText('成功');
  await expect(page.getByTestId('run-history-12')).toContainText('2 次尝试');
  await expect(page.getByTestId('run-history-11')).toContainText('失败');

  await page.getByTestId('run-history-12').click();
  await expect(page.getByText('第 1 次执行失败，1s 后重试')).toBeVisible();
  await expect(page.getByText('close_cover → cover.curtain_1').first()).toBeVisible();
});

function urlPath(route: import('@playwright/test').Route) {
  return new URL(route.request().url()).pathname;
}


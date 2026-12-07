import { expect, test } from '@playwright/test';

/**
 * Audit log query page — API mocked in the browser so the test does not need
 * the FastAPI backend.
 */

const logs = [
  {
    id: 1,
    actor: 'admin',
    action: 'auth.login',
    target: 'user:1',
    detail: {},
    ts: '2026-12-07T11:00:00',
  },
  {
    id: 2,
    actor: 'admin',
    action: 'device.command',
    target: 'entity:light.light_1',
    detail: { service: 'turn_on', source: 'api' },
    ts: '2026-12-07T10:00:00',
  },
];

test('filters audit logs and expands detail payloads', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  let lastQuery = null;

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const url = new URL(route.request().url());
      const path = url.pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/audit/actions') {
        return route.fulfill({ json: { items: ['auth.login', 'device.command'] } });
      }
      if (path === '/api/audit') {
        lastQuery = url.searchParams;
        const actor = url.searchParams.get('actor') || '';
        const action = url.searchParams.get('action') || '';
        const items = logs.filter(
          (item) =>
            (!actor || item.actor.includes(actor)) && (!action || item.action === action),
        );
        return route.fulfill({
          json: { items, total: items.length, limit: 50, offset: 0 },
        });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/audit');
  await expect(page.getByTestId('audit-page')).toBeVisible();
  await expect(page.getByTestId('audit-row-1')).toContainText('auth.login');
  await expect(page.getByTestId('audit-row-2')).toContainText('device.command');

  await page.getByTestId('audit-actor').fill('admin');
  await page.getByTestId('audit-action').selectOption('auth.login');
  await page.getByTestId('audit-search').click();

  await expect.poll(() => lastQuery?.get('actor')).toBe('admin');
  expect(lastQuery?.get('action')).toBe('auth.login');
  expect(lastQuery?.get('hours')).toBe('24');
  await expect(page.getByTestId('audit-row-1')).toBeVisible();
  await expect(page.getByTestId('audit-row-2')).toHaveCount(0);
  await expect(page.getByText('共 1 条记录')).toBeVisible();

  await page.getByRole('button', { name: '重置' }).click();
  await expect(page.getByTestId('audit-row-2')).toBeVisible();
  await page.getByTestId('audit-row-2').getByText('查看').click();
  await expect(page.getByTestId('audit-row-2').locator('pre')).toContainText('turn_on');
});

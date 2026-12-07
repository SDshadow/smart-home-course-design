import { expect, test } from '@playwright/test';

/**
 * Notification center — persisted history and read state, with the API mocked
 * in the browser so the test does not need the FastAPI backend.
 */

test('lists persisted notifications and marks them read', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  const notifications = [
    {
      id: 1,
      title: '门铃',
      message: '前门有人按门铃',
      source: 'automation',
      createdAt: '2026-12-07T11:00:00',
      readAt: null,
      read: false,
    },
    {
      id: 2,
      title: '夜间提醒',
      message: '客厅主灯已关闭',
      source: 'automation',
      createdAt: '2026-12-07T10:00:00',
      readAt: null,
      read: false,
    },
  ];
  const readIds = new Set();
  let markAllCalls = 0;

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const path = url.pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/notifications' && request.method() === 'GET') {
        const unreadOnly = url.searchParams.get('unread_only') === 'true';
        const limit = Number(url.searchParams.get('limit') || '50');
        const unread = notifications.filter((item) => !readIds.has(item.id)).length;
        let items = notifications
          .filter((item) => !unreadOnly || !readIds.has(item.id))
          .map((item) => ({
            ...item,
            read: readIds.has(item.id),
            readAt: readIds.has(item.id) ? '2026-12-07T12:00:00' : null,
          }));
        if (limit === 1) items = items.slice(0, 1);
        return route.fulfill({ json: { items, unread } });
      }
      if (path === '/api/notifications/read-all' && request.method() === 'POST') {
        markAllCalls += 1;
        notifications.forEach((item) => readIds.add(item.id));
        return route.fulfill({ json: { ok: true, changed: notifications.length, unread: 0 } });
      }
      if (/^\/api\/notifications\/\d+\/read$/.test(path) && request.method() === 'POST') {
        const id = Number(path.split('/')[3]);
        readIds.add(id);
        return route.fulfill({
          json: {
            ...notifications.find((item) => item.id === id),
            read: true,
            readAt: '2026-12-07T12:00:00',
          },
        });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/notifications');
  await expect(page.getByTestId('notification-center')).toBeVisible();
  await expect(page.getByText('当前 2 条未读。')).toBeVisible();
  await expect(page.getByTestId('notification-badge')).toHaveText('2');
  await expect(page.getByTestId('notification-1')).toContainText('前门有人按门铃');
  await expect(page.getByTestId('notification-2')).toContainText('客厅主灯已关闭');

  await page.getByTestId('mark-read-1').click();
  await expect(page.getByTestId('notification-1')).toContainText('已读');
  await expect(page.getByTestId('notification-badge')).toHaveText('1');

  await page.getByTestId('filter-unread').click();
  await expect(page.getByTestId('notification-1')).toHaveCount(0);
  await expect(page.getByTestId('notification-2')).toBeVisible();

  await page.getByTestId('mark-all-read').click();
  await expect.poll(() => markAllCalls).toBe(1);
  await expect(page.getByTestId('notification-badge')).toHaveCount(0);
  await expect(page.getByText('没有未读通知')).toBeVisible();
});

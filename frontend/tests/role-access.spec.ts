import { expect, test } from '@playwright/test';

const users = {
  guest: { username: 'guest', display_name: '访客', role: 'guest', permissions: ['view'] },
  member: {
    username: 'member',
    display_name: '家庭成员',
    role: 'member',
    permissions: ['control', 'edit', 'view'],
  },
  admin: {
    username: 'admin',
    display_name: '家庭管理员',
    role: 'admin',
    permissions: ['admin', 'control', 'edit', 'view'],
  },
} as const;

async function mockDashboard(page: any, role: keyof typeof users) {
  await page.addInitScript((currentUser) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, users[role]);

  await page.route(
    (url: URL) => url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws'),
    (route: any) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: users[role] });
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
      if (path === '/api/entities') {
        return route.fulfill({
          json: {
            items: [
              {
                entityId: 'light.light_1',
                name: '客厅主灯',
                domain: 'light',
                state: 'on',
                unit: null,
                device: { areaName: '客厅' },
              },
            ],
          },
        });
      }
      if (path === '/api/scenes') {
        return route.fulfill({
          json: [{ id: 1, name: '回家模式', description: '打开客厅灯光', enabled: true }],
        });
      }
      if (path === '/api/automation') {
        return route.fulfill({ json: [] });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({ json: { rooms: [] } });
      }
      return route.fulfill({ json: [] });
    },
  );
}

test('guest gets a read-only dashboard and no admin navigation', async ({ page }) => {
  await mockDashboard(page, 'guest');
  await page.goto('/dashboard');

  await expect(page.getByTestId('role-badge')).toHaveText('访客');
  await expect(page.getByTestId('guest-notice')).toBeVisible();
  await expect(page.getByTestId('open-layout-editor')).toHaveCount(0);
  await expect(page.getByRole('link', { name: '审计' })).toHaveCount(0);
  await expect(page.getByTestId('entity-toggle-light.light_1')).toBeDisabled();
  await expect(page.getByRole('button', { name: /回家模式/ })).toBeDisabled();
});

test('member can control devices and edit layout but cannot open audit', async ({ page }) => {
  await mockDashboard(page, 'member');
  await page.goto('/dashboard');

  await expect(page.getByTestId('role-badge')).toHaveText('成员');
  await expect(page.getByTestId('guest-notice')).toHaveCount(0);
  await expect(page.getByTestId('open-layout-editor')).toBeVisible();
  await expect(page.getByRole('link', { name: '审计' })).toHaveCount(0);
  await expect(page.getByTestId('entity-toggle-light.light_1')).toBeEnabled();
  await expect(page.getByRole('button', { name: /回家模式/ })).toBeEnabled();
});

test('admin sees the audit navigation entry', async ({ page }) => {
  await mockDashboard(page, 'admin');
  await page.goto('/dashboard');

  await expect(page.getByTestId('role-badge')).toHaveText('管理员');
  await expect(page.getByRole('link', { name: '智能联动' })).toBeVisible();
  await expect(page.getByRole('link', { name: '日志' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: '审计' })).toHaveCount(0);
  await page.getByTestId('nav-more').click();
  await expect(page.getByRole('link', { name: '日志' })).toBeVisible();
  await expect(page.getByRole('link', { name: '通知' })).toBeVisible();
  await expect(page.getByRole('link', { name: '审计' })).toBeVisible();
  await expect(page.getByRole('link', { name: '环境' })).toBeVisible();
  await expect(page.getByRole('link', { name: '集成' })).toBeVisible();
  await expect(page.getByRole('link', { name: '设置' })).toBeVisible();
  await expect(page.getByTestId('entity-toggle-light.light_1')).toBeEnabled();
});

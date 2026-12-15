import { expect, test } from '@playwright/test';

/**
 * Mobile dashboard layout — API mocked in the browser, viewport set to a
 * typical phone size (iPhone 12/13/14 logical resolution).
 */

test.use({ viewport: { width: 390, height: 844 } });

test('dashboard uses a compact mobile layout without horizontal overflow', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  await page.route(
    (url) => url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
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
              {
                entityId: 'sensor.temp_1',
                name: '客厅温度',
                domain: 'sensor',
                state: '24.5',
                unit: '℃',
                device: { areaName: '客厅' },
              },
              {
                entityId: 'switch.plug_1',
                name: '书房插座',
                domain: 'switch',
                state: 'off',
                unit: null,
                device: { areaName: '书房' },
              },
            ],
          },
        });
      }
      if (path === '/api/scenes') {
        return route.fulfill({
          json: [
            { id: 1, name: '回家模式', description: '打开客厅灯光', enabled: true },
            { id: 2, name: '睡眠模式', description: '关闭公共区域灯光', enabled: true },
          ],
        });
      }
      if (path === '/api/automation') {
        return route.fulfill({
          json: [
            { id: 1, name: '傍晚自动合帘', enabled: true, lastTriggered: '2026-12-07T18:00:00' },
          ],
        });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({
          json: {
            rooms: [{ roomName: '客厅', temperature: 24.5, humidity: 52, occupancy: true }],
          },
        });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { name: '概览' })).toBeVisible();
  await expect(page.getByText('客厅主灯')).toBeVisible();

  // The whole page must fit the viewport; navigation scrolls horizontally inside itself.
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);

  // Six stat cards collapse into a two-column grid instead of one very tall column.
  const statColumns = await page
    .locator('.stat-row')
    .evaluate((node) => getComputedStyle(node).gridTemplateColumns.split(' ').length);
  expect(statColumns).toBe(2);

  // Entity tiles stack in one full-width column and remain interactive.
  const entityColumns = await page
    .locator('.dash-entity-grid')
    .first()
    .evaluate((node) => getComputedStyle(node).gridTemplateColumns.split(' ').length);
  expect(entityColumns).toBe(1);
  await expect(page.locator('.dash-entity .switch').first()).toBeVisible();

  // Primary navigation stays reachable (scrollable pill row) on a phone viewport.
  await expect(page.getByRole('link', { name: '概览' })).toBeVisible();
  await page.getByTestId('nav-more').click();
  await expect(page.getByRole('link', { name: '设置' })).toBeVisible();
  await page.keyboard.press('Escape');

  // The layout editor still opens and fits without widening the page.
  await page.getByTestId('open-layout-editor').click();
  await expect(page.getByTestId('layout-editor')).toBeVisible();
  await expect(page.getByTestId('save-layout')).toBeVisible();
  await expect(page.getByTestId('layout-drag-areas')).toBeVisible();

  const editorOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(editorOverflow).toBeLessThanOrEqual(1);

  // Arrow controls remain usable as the keyboard-accessible fallback.
  await page.getByTestId('layout-up-automations').click();
  await expect
    .poll(() =>
      page.locator('.layout-list > li').evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-testid')),
      ),
    )
    .toEqual([
      'layout-item-stats',
      'layout-item-scenes',
      'layout-item-automations',
      'layout-item-areas',
    ]);
});

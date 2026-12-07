import { expect, test } from '@playwright/test';

/**
 * Dashboard layout persistence — API mocked in the browser so the test does
 * not need the FastAPI backend.
 */

test('loads, edits and saves dashboard section order and visibility', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  let savedData = {
    version: 1,
    sections: [
      { id: 'scenes', visible: true },
      { id: 'stats', visible: false },
      { id: 'areas', visible: true },
      { id: 'automations', visible: true },
    ],
  };

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'GET') {
        return route.fulfill({ json: { data: savedData, updatedAt: null } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'PUT') {
        savedData = request.postDataJSON().data;
        return route.fulfill({
          json: { data: savedData, updatedAt: '2026-12-07T12:00:00' },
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
        return route.fulfill({ json: [] });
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

  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { name: '概览' })).toBeVisible();
  await expect(page.getByText('快捷场景')).toBeVisible();
  await expect(page.getByText('实体总数')).toHaveCount(0);
  await expect(page.getByText('客厅主灯')).toBeVisible();

  await page.getByTestId('open-layout-editor').click();
  await expect(page.getByTestId('layout-editor')).toBeVisible();
  await expect(page.getByTestId('layout-item-scenes')).toBeVisible();

  await page.getByTestId('layout-visible-stats').check();
  await page.getByTestId('layout-up-automations').click();
  await page.getByTestId('save-layout').click();

  await expect(page.getByTestId('layout-editor')).toHaveCount(0);
  await expect(page.getByText('实体总数')).toBeVisible();
  expect(savedData.sections.map((item) => item.id)).toEqual([
    'scenes',
    'stats',
    'automations',
    'areas',
  ]);
  expect(savedData.sections.every((item) => item.visible)).toBe(true);
});

test('reorders sections by dragging the handle and saves the dragged order', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  let savedData = {
    version: 1,
    sections: [
      { id: 'stats', visible: true },
      { id: 'scenes', visible: true },
      { id: 'areas', visible: true },
      { id: 'automations', visible: true },
    ],
  };

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'GET') {
        return route.fulfill({ json: { data: savedData, updatedAt: null } });
      }
      if (path === '/api/dashboard/layout' && request.method() === 'PUT') {
        savedData = request.postDataJSON().data;
        return route.fulfill({
          json: { data: savedData, updatedAt: '2026-12-07T12:00:00' },
        });
      }
      if (path === '/api/entities') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/scenes') {
        return route.fulfill({ json: [] });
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

  await page.goto('/dashboard');
  await page.getByTestId('open-layout-editor').click();
  await expect(page.getByTestId('layout-editor')).toBeVisible();

  await page.getByTestId('layout-drag-automations').dragTo(page.getByTestId('layout-item-stats'));

  await expect
    .poll(() =>
      page.locator('.layout-list > li').evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute('data-testid')),
      ),
    )
    .toEqual([
      'layout-item-automations',
      'layout-item-stats',
      'layout-item-scenes',
      'layout-item-areas',
    ]);

  await page.getByTestId('save-layout').click();
  await expect(page.getByTestId('layout-editor')).toHaveCount(0);
  expect(savedData.sections.map((item) => item.id)).toEqual([
    'automations',
    'stats',
    'scenes',
    'areas',
  ]);
});

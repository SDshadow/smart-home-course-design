import { expect, test } from '@playwright/test';

/**
 * Editor 2D regression: the floorplan editor intentionally has no 3D view.
 * Furniture blocks show enlarged Chinese names instead of English codes.
 */

const objects = [
  {
    id: 'wall-1',
    type: 'wall',
    start: [0, 0],
    end: [520, 0],
    depth: 15,
  },
  {
    id: 'wall-2',
    type: 'wall',
    start: [520, 0],
    end: [520, 400],
    depth: 15,
  },
  {
    id: 'sofa-1',
    type: 'furniture',
    subType: 'sofa',
    name: '客厅沙发',
    x: 180,
    y: 160,
    width: 190,
    height: 90,
    depth: 82,
    rotation: 0,
    color: '#8b5cf6',
  },
  {
    id: 'table-1',
    type: 'furniture',
    subType: 'table',
    name: '餐桌',
    x: 180,
    y: 280,
    width: 120,
    height: 70,
    depth: 76,
    rotation: 0,
    color: '#b45309',
  },
  {
    id: 'sensor-1',
    type: 'furniture',
    subType: 'sensor',
    name: '客厅人体传感器',
    x: 320,
    y: 120,
    width: 12,
    height: 12,
    depth: 5,
    rotation: 0,
    color: '#d4d4d4',
  },
];

test('editor is 2D-only and shows enlarged Chinese furniture labels', async ({ page }) => {
  test.setTimeout(90_000);
  const consoleErrors: string[] = [];
  page.on('console', (message) => {
    if (message.type() !== 'error') return;
    // The mocked auth token cannot open the real dev-server WebSocket.
    if (message.text().includes('WebSocket connection')) return;
    consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => consoleErrors.push(error.message));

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
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/auth/me') {
        return route.fulfill({
          json: {
            username: 'admin',
            role: 'admin',
            homeId: 1,
            permissions: ['admin', 'control', 'edit', 'view'],
          },
        });
      }
      if (path === '/api/floorplan') {
        return route.fulfill({ json: { revision: 1, data: { version: 1, objects } } });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/editor');
  await expect(page.locator('.app-nav')).toBeVisible();
  await expect(page.getByRole('link', { name: '户型编辑' })).toHaveClass(/active/);
  await expect(page.getByTestId('canvas-2d')).toBeVisible();
  await expect(page.getByTestId('view-toggle-3d')).toHaveCount(0);
  await expect(page.getByTestId('canvas-3d')).toHaveCount(0);
  await expect(page.getByRole('button', { name: /3D 视图/ })).toHaveCount(0);
  await expect(page.getByText('2D 平面', { exact: true })).toBeVisible();

  const sofa = page.getByTestId('canvas-object-sofa');
  await expect(sofa).toBeVisible();
  await expect(sofa).toContainText('客厅沙发');
  await expect(sofa).not.toContainText('SOFA');

  const table = page.getByTestId('canvas-object-table');
  await expect(table).toContainText('餐桌');
  await expect(table).not.toContainText('TBL');

  const sofaLabel = page.getByTestId('canvas-label-sofa-1');
  const fontSize = await sofaLabel.evaluate((node) => parseFloat(getComputedStyle(node).fontSize));
  expect(fontSize).toBeGreaterThanOrEqual(12);

  const sensor = page.getByTestId('canvas-object-sensor');
  await expect(sensor).toContainText('感');
  await expect(sensor).not.toContainText('SNS');

  expect(consoleErrors).toEqual([]);
});

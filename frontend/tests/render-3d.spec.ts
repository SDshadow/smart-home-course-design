import { expect, test } from '@playwright/test';

/**
 * 3D renderer smoke test: the editor must mount the WebGL scene, run the
 * postprocessing pipeline and switch back to 2D without console errors.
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
    x: 180,
    y: 280,
    width: 120,
    height: 70,
    depth: 76,
    rotation: 0,
    color: '#b45309',
  },
];

test('renders the 3D scene with materials and postprocessing', async ({ page }) => {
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
  await page.getByTestId('view-toggle-3d').click();

  const host = page.getByTestId('canvas-3d');
  await expect(host).toBeVisible();
  const canvas = host.locator('canvas');
  await expect(canvas).toBeVisible();
  await expect
    .poll(() => canvas.evaluate((element: HTMLCanvasElement) => element.width), {
      timeout: 15000,
    })
    .toBeGreaterThan(300);
  await expect
    .poll(() => canvas.evaluate((element: HTMLCanvasElement) => element.height), {
      timeout: 15000,
    })
    .toBeGreaterThan(300);

  const renderInfo = await canvas.evaluate((element: HTMLCanvasElement) => {
    const gl = element.getContext('webgl2');
    return {
      width: element.width,
      height: element.height,
      webgl2: Boolean(gl),
      renderer: gl ? gl.getParameter(gl.VERSION) : null,
    };
  });

  expect(renderInfo.webgl2).toBe(true);
  expect(renderInfo.width).toBeGreaterThan(300);
  expect(renderInfo.height).toBeGreaterThan(300);

  // Let the first frames (environment PMREM + AO) settle.
  await page.waitForTimeout(1200);
  const frame = await canvas.screenshot();
  expect(frame.byteLength).toBeGreaterThan(15000);

  await page.getByTestId('view-toggle-2d').click();
  await expect(page.getByTestId('canvas-2d')).toBeVisible();

  expect(consoleErrors).toEqual([]);
});

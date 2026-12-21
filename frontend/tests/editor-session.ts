import type { Page } from '@playwright/test';

/**
 * Catalog entries the legacy editor specs locate by English test ids.
 * Names mirror the original sidebar catalog; geometry matches the seed types.
 */
const editorCatalog = [
  {
    id: 1,
    key: 'sofa',
    name: 'Sofa',
    category: 'furniture',
    subType: 'sofa',
    icon: 'SOFA',
    width: 200,
    height: 80,
    depth: 85,
    color: '#6366F1',
    price: 0,
    capabilities: {},
  },
  {
    id: 2,
    key: 'bed',
    name: 'Queen Bed',
    category: 'furniture',
    subType: 'bed',
    icon: 'BED',
    width: 160,
    height: 200,
    depth: 50,
    color: '#8B5CF6',
    price: 0,
    capabilities: {},
  },
  {
    id: 3,
    key: 'table',
    name: 'Dining Table',
    category: 'furniture',
    subType: 'table',
    icon: 'TBL',
    width: 160,
    height: 90,
    depth: 75,
    color: '#A16207',
    price: 0,
    capabilities: {},
  },
  {
    id: 4,
    key: 'door',
    name: 'Single Door',
    category: 'doors',
    subType: 'door',
    icon: 'DR',
    width: 90,
    height: 15,
    depth: 210,
    color: '#92400E',
    price: 0,
    capabilities: {},
  },
  {
    id: 5,
    key: 'window',
    name: 'Window',
    category: 'doors',
    subType: 'window',
    icon: 'WIN',
    width: 120,
    height: 10,
    depth: 120,
    color: '#0EA5E9',
    price: 0,
    capabilities: {},
  },
];

/**
 * Open the 2D editor as an authenticated admin with mocked APIs.
 * Keeps the legacy editor specs independent of the login flow and backend.
 */
export async function openEditor(page: Page) {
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
        if (request.method() === 'PUT') {
          return route.fulfill({ json: { revision: 2, devices: [] } });
        }
        return route.fulfill({
          json: { revision: 1, data: { version: 1, objects: [] } },
        });
      }
      if (path === '/api/furniture-types') {
        return route.fulfill({ json: editorCatalog });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/editor');
  await page.getByTestId('canvas-2d').waitFor();
}

import { expect, test } from '@playwright/test';

/**
 * Scene creation from Smart Linkage supports a group of actions.
 * A created scene must POST every action row with its own target/capability/value.
 */

const user = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

test('creating a scene submits a group of actions', async ({ page }) => {
  const scenes: any[] = [];
  let createdBody: any = null;

  await page.addInitScript((currentUser) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(currentUser));
  }, user);

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      if (path === '/api/auth/me') return route.fulfill({ json: user });
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      if (path === '/api/devices') return route.fulfill({ json: { total: 0, items: [] } });
      if (path === '/api/rooms') return route.fulfill({ json: [] });
      if (path === '/api/furniture-types') return route.fulfill({ json: [] });
      if (path === '/api/automation') return route.fulfill({ json: [] });
      if (path === '/api/env/latest') return route.fulfill({ json: { rooms: [] } });
      if (path === '/api/scenes' && request.method() === 'POST') {
        createdBody = request.postDataJSON();
        const scene = {
          id: scenes.length + 1,
          key: createdBody.key,
          name: createdBody.name,
          icon: createdBody.icon,
          description: createdBody.description,
          enabled: true,
          priority: createdBody.priority,
          actions: createdBody.actions,
          lastRunAt: null,
        };
        scenes.push(scene);
        return route.fulfill({ json: scene });
      }
      if (path === '/api/scenes') return route.fulfill({ json: scenes });
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/linkage?tab=scenes');
  await expect(page.getByRole('heading', { name: '智能联动' })).toBeVisible();

  await page.getByRole('button', { name: '新增场景' }).click();
  await expect(page.getByTestId('scene-form')).toBeVisible();
  await expect(page.getByTestId('scene-action-0')).toBeVisible();
  await expect(page.getByTestId('scene-action-0-remove')).toBeDisabled();

  await page.getByTestId('scene-name').fill('回家模式');

  // Action 1: 打开客厅灯
  await page.getByTestId('scene-action-0-room').selectOption('客厅');
  await page.getByTestId('scene-action-0-type').selectOption('light');
  await page.getByTestId('scene-action-0-capability').selectOption('power');
  await page.getByTestId('scene-action-0-value').selectOption('on');

  // Action 2: 主卧空调调到 26°C
  await page.getByTestId('scene-add-action').click();
  await expect(page.getByTestId('scene-action-1')).toBeVisible();
  await page.getByTestId('scene-action-1-room').selectOption('主卧');
  await page.getByTestId('scene-action-1-type').selectOption('ac');
  await page.getByTestId('scene-action-1-capability').selectOption('target_temp');
  await page.getByTestId('scene-action-1-value').fill('26');

  // Action 3: 客厅窗帘打开到 60%
  await page.getByTestId('scene-add-action').click();
  await expect(page.getByTestId('scene-action-2')).toBeVisible();
  await page.getByTestId('scene-action-2-room').selectOption('客厅');
  await page.getByTestId('scene-action-2-type').selectOption('curtain');
  await page.getByTestId('scene-action-2-capability').selectOption('opening');
  await page.getByTestId('scene-action-2-value').fill('60');

  await expect(page.getByTestId('scene-form-foot')).toContainText('共 3 个动作');
  await page.getByTestId('scene-submit').click();

  await expect(page.getByTestId('scene-form')).toHaveCount(0);
  await expect(page.getByText('回家模式')).toBeVisible();
  await expect(page.locator('.scene-card .scene-actions li')).toHaveCount(3);

  expect(createdBody).not.toBeNull();
  expect(createdBody.name).toBe('回家模式');
  expect(createdBody.actions).toEqual([
    { target: { room: '客厅', type: 'light' }, capability: 'power', value: true },
    { target: { room: '主卧', type: 'ac' }, capability: 'target_temp', value: 26 },
    { target: { room: '客厅', type: 'curtain' }, capability: 'opening', value: 60 },
  ]);

  // Removing a middle action updates the rows before saving again.
  await page.getByRole('button', { name: '新增场景' }).click();
  await page.getByTestId('scene-add-action').click();
  await page.getByTestId('scene-add-action').click();
  await page.getByTestId('scene-action-1-remove').click();
  await expect(page.getByTestId('scene-action-0')).toBeVisible();
  await expect(page.getByTestId('scene-action-1')).toBeVisible();
  await expect(page.getByTestId('scene-action-2')).toHaveCount(0);
});

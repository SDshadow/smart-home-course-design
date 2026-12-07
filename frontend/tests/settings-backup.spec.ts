import { expect, test } from '@playwright/test';

/**
 * Configuration backup panel on the settings page. All API responses mirror the
 * FastAPI shapes so the test exercises the real UI flow without a backend.
 */

const admin = {
  username: 'admin',
  display_name: '家庭管理员',
  role: 'admin',
  permissions: ['admin', 'control', 'edit', 'view'],
};

const summary = { devices: 6, scenes: 3, automations: 2, rooms: 4 };

test('admin exports, snapshots, restores and deletes configuration backups', async ({ page }) => {
  await page.addInitScript((user) => {
    localStorage.setItem('smarthome_token', 'test-token');
    localStorage.setItem('smarthome_user', JSON.stringify(user));
  }, admin);

  let snapshots = [
    {
      id: 11,
      label: '自动快照',
      kind: 'scheduled',
      createdAt: '2026-12-07T10:00:00+08:00',
      size: 2048,
      home: { id: 1, name: '我的家' },
      summary,
    },
  ];
  let createdBody: { label?: string } | null = null;
  let restoredSnapshotPath = '';
  let restoreBody: { data?: { version?: number } } | null = null;

  await page.route(
    (url) => url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws'),
    (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const path = url.pathname;

      if (path === '/api/auth/me') return route.fulfill({ json: admin });
      if (path === '/api/settings') {
        return route.fulfill({
          json: {
            comfort: {
              summer_range: [24, 28],
              winter_range: [18, 22],
              hysteresis: 1,
              humidity_coeff: 0.04,
            },
            environment: { month: 12, outdoor_temp: 5, override: {} },
          },
        });
      }
      if (path === '/api/devices') return route.fulfill({ json: { items: [] } });
      if (path === '/api/env/latest') return route.fulfill({ json: { rooms: [] } });
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }

      if (path === '/api/backup/snapshots' && request.method() === 'GET') {
        return route.fulfill({ json: { items: snapshots } });
      }
      if (path === '/api/backup/snapshots' && request.method() === 'POST') {
        createdBody = request.postDataJSON();
        const snapshot = {
          id: 12,
          label: createdBody?.label || '手动快照',
          kind: 'manual',
          createdAt: '2026-12-07T11:00:00+08:00',
          size: 2048,
          home: { id: 1, name: '我的家' },
          summary,
        };
        snapshots = [snapshot, ...snapshots];
        return route.fulfill({ json: snapshot });
      }
      if (path.startsWith('/api/backup/snapshots/') && path.endsWith('/restore')) {
        restoredSnapshotPath = path;
        return route.fulfill({
          json: {
            ok: true,
            snapshotId: 11,
            restored: { devices: 6, scenes: 3, automations: 2 },
            entities: 21,
            home: { id: 1, name: '我的家' },
          },
        });
      }
      if (path.startsWith('/api/backup/snapshots/') && request.method() === 'DELETE') {
        const id = Number(path.split('/').pop());
        snapshots = snapshots.filter((item) => item.id !== id);
        return route.fulfill({ json: { ok: true, id } });
      }
      if (path === '/api/backup/export') {
        return route.fulfill({
          json: {
            version: 1,
            exportedAt: '2026-12-07T11:00:00+08:00',
            home: { id: 1, name: '我的家' },
            summary,
            tables: {
              rooms: [],
              furniture_types: [],
              floorplans: [],
              furniture: [],
              devices: [],
              scenes: [],
              automation_rules: [],
              automations: [],
              app_settings: [],
              dashboard_layouts: [],
            },
          },
        });
      }
      if (path === '/api/backup/restore' && request.method() === 'POST') {
        restoreBody = request.postDataJSON();
        return route.fulfill({
          json: {
            ok: true,
            restored: { devices: 6, scenes: 3, automations: 2 },
            entities: 21,
            home: { id: 1, name: '我的家' },
          },
        });
      }
      return route.fulfill({ json: [] });
    },
  );

  await page.goto('/settings');
  await expect(page.getByTestId('backup-panel')).toBeVisible();
  await expect(page.getByTestId('snapshot-11')).toContainText('自动快照');
  await expect(page.getByTestId('snapshot-11')).toContainText('6 台设备');

  const downloadPromise = page.waitForEvent('download');
  await page.getByTestId('export-backup').click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^smart-home-backup-\d{4}-\d{2}-\d{2}\.json$/);

  await page.getByTestId('snapshot-label').fill('答辩基线');
  await page.getByTestId('create-snapshot').click();
  await expect(page.getByText('快照「答辩基线」已创建')).toBeVisible();
  await expect(page.getByTestId('snapshot-12')).toContainText('答辩基线');
  expect(createdBody?.label).toBe('答辩基线');

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByTestId('restore-snapshot-11').click();
  await expect(page.getByText('已从快照「自动快照」恢复 6 台设备')).toBeVisible();
  expect(restoredSnapshotPath).toBe('/api/backup/snapshots/11/restore');

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByTestId('restore-file').setInputFiles({
    name: 'backup.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify({ version: 1, tables: { rooms: [] } })),
  });
  await expect(page.getByText('配置已恢复：6 台设备、3 个场景、2 条自动化')).toBeVisible();
  expect(restoreBody?.data?.version).toBe(1);

  await page.getByTestId('delete-snapshot-12').click();
  await expect(page.getByTestId('snapshot-12')).toHaveCount(0);
  await expect(page.getByText('快照已删除')).toBeVisible();
});

import { chromium } from '@playwright/test';
import fs from 'node:fs/promises';

const BASE = process.env.BENCH_BASE_URL || 'http://localhost:8080';
const USERNAME = process.env.BENCH_USER || 'admin';
const PASSWORD = process.env.BENCH_PASSWORD || 'admin123';

const browser = await chromium.launch({
  headless: true,
  args: ['--use-angle=d3d11', '--enable-gpu'],
});
const context = await browser.newContext({
  viewport: { width: 1600, height: 1000 },
  deviceScaleFactor: 1,
});
const request = context.request;

const login = await request.post(`${BASE}/api/auth/login`, {
  data: { username: USERNAME, password: PASSWORD },
});
if (!login.ok()) throw new Error(`login failed: ${login.status()}`);
const { access_token: token } = await login.json();
const headers = { Authorization: `Bearer ${token}` };

const devicesResponse = await request.get(`${BASE}/api/devices`, { headers });
const devices = (await devicesResponse.json()).items || [];
const lights = devices.filter((device) => device.typeKey === 'light');

const setAllLights = async (value) => {
  for (const light of lights) {
    await request.post(`${BASE}/api/devices/${light.id}/commands`, {
      headers,
      data: { capability: 'power', value },
    });
  }
};

await setAllLights(true);

const page = await context.newPage();
await page.addInitScript(
  ({ accessToken }) => {
    localStorage.setItem('smarthome_token', accessToken);
    localStorage.setItem(
      'smarthome_user',
      JSON.stringify({ username: 'admin', role: 'admin', homeId: 1 }),
    );
  },
  { accessToken: token },
);

await page.goto(`${BASE}/view3d?perf=1`, { waitUntil: 'networkidle' });
await page.waitForFunction(() => Boolean(window.__view3dPerf), null, { timeout: 30_000 });
await page.waitForTimeout(2500);

const measure = async (label, action, duration) => {
  await page.evaluate(() => window.__view3dPerf.reset());
  await action();
  await page.waitForTimeout(duration);
  const snapshot = await page.evaluate(() => window.__view3dPerf.snapshot());
  return { label, ...snapshot };
};

const results = [];
results.push(await measure('idle-all-lights', async () => {}, 4000));
results.push(
  await measure(
    'hover-living',
    async () => {
      await page.mouse.move(500, 500);
    },
    3000,
  ),
);
results.push(
  await measure(
    'select-living',
    async () => {
      await page.mouse.click(500, 500);
    },
    3000,
  ),
);
results.push(
  await measure(
    'view-switch',
    async () => {
      for (const view of ['north', 'east', 'west', 'south']) {
        await page.getByTestId(`view3d-view-${view}`).click();
        await page.waitForTimeout(250);
      }
    },
    800,
  ),
);

await setAllLights(false);
await page.waitForTimeout(1200);
results.push(await measure('idle-no-lights', async () => {}, 3000));
results.push(
  await measure(
    'hover-no-lights',
    async () => {
      await page.mouse.move(500, 500);
    },
    2000,
  ),
);

const navigation = await page.evaluate(() => {
  const entry = performance.getEntriesByType('navigation')[0];
  const resources = performance.getEntriesByType('resource');
  const sum = (suffix) =>
    resources
      .filter((item) => item.name.endsWith(suffix))
      .reduce((total, item) => total + (item.transferSize || 0), 0);
  return {
    domContentLoaded: Math.round(entry.domContentLoadedEventEnd),
    load: Math.round(entry.loadEventEnd),
    jsTransfer: sum('.js'),
    cssTransfer: sum('.css'),
  };
});

const renderer = await page.evaluate(() => {
  const canvas = document.querySelector('canvas');
  if (!canvas) return null;
  const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
  if (!gl) return null;
  const extension = gl.getExtension('WEBGL_debug_renderer_info');
  return {
    vendor: extension ? gl.getParameter(extension.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    renderer: extension
      ? gl.getParameter(extension.UNMASKED_RENDERER_WEBGL)
      : gl.getParameter(gl.RENDERER),
    hardwareConcurrency: navigator.hardwareConcurrency,
    deviceMemory: navigator.deviceMemory ?? null,
  };
});

const cdp = await context.newCDPSession(page);
await cdp.send('Performance.enable');
const metrics = (await cdp.send('Performance.getMetrics')).metrics;
const selectedMetrics = Object.fromEntries(
  metrics
    .filter((metric) =>
      [
        'JSHeapUsedSize',
        'JSHeapTotalSize',
        'Nodes',
        'LayoutCount',
        'RecalcStyleCount',
        'TaskDuration',
        'ScriptDuration',
      ].includes(metric.name),
    )
    .map((metric) => [metric.name, metric.value]),
);

const output = { base: BASE, renderer, navigation, results, metrics: selectedMetrics };
console.log(JSON.stringify(output, null, 2));
await fs.writeFile('benchmark-view3d.json', JSON.stringify(output, null, 2));
await browser.close();

/* eslint-disable */
/**
 * 非功能指标测量（首屏 + 50 件家具帧率）。
 *
 * 前置：
 *   1) 后端跑在 http://127.0.0.1:8000
 *   2) 前端生产构建并预览：cd frontend; npm run build; npm run preview -- --port 4173
 *   3) 机器上有 Chrome（默认路径 C:\Program Files\Google\Chrome\Application\chrome.exe）
 *
 * 用法（在 frontend 目录下执行，借用其 node_modules 里的 playwright-core）：
 *   node ../tools/perf/measure_ui.cjs
 *
 * 说明：通过 CDP 连接「有头但移到屏幕外」的 Chrome，避免无头模式退化为软件渲染
 *       （SwiftShader 下 3D 只有 ~9FPS，会被误判为性能不达标）。
 */
const { chromium } = require('playwright-core');
const { spawn } = require('node:child_process');
const os = require('node:os');
const path = require('node:path');
const fs = require('node:fs');

const PREVIEW = process.env.PREVIEW_URL || 'http://127.0.0.1:4173';
const API = process.env.API_URL || 'http://127.0.0.1:8000';
const CHROME = process.env.CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PROFILE = path.join(os.tmpdir(), 'perf-chrome-profile');
const PORT = Number(process.env.CDP_PORT || 9333);

async function login() {
  const res = await fetch(`${API}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'admin', password: 'admin123' }),
  });
  if (!res.ok) throw new Error(`login failed: ${res.status}`);
  return res.json();
}

function waitPort(ms = 20000) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tick = () => {
      fetch(`http://127.0.0.1:${PORT}/json/version`)
        .then((r) => r.json())
        .then(resolve)
        .catch(() => {
          if (Date.now() - start > ms) reject(new Error('chrome devtools port timeout'));
          else setTimeout(tick, 300);
        });
    };
    tick();
  });
}

async function measureFirstScreen(ctx, label, url) {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1366, height: 768 });
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'load', timeout: 60000 });
  const wallMs = Date.now() - t0;
  const metrics = await page.evaluate(() => {
    const nav = performance.getEntriesByType('navigation')[0] || {};
    const paints = performance
      .getEntriesByType('paint')
      .filter((e) => e.name === 'first-contentful-paint' || e.name === 'first-paint')
      .map((e) => ({ name: e.name, startTime: Math.round(e.startTime) }));
    const res = performance.getEntriesByType('resource');
    const bytes = res.reduce((sum, r) => sum + (r.transferSize || 0), 0);
    return {
      dclMs: Math.round(nav.domContentLoadedEventEnd || 0),
      loadMs: Math.round(nav.loadEventEnd || 0),
      transferKB: Math.round(bytes / 1024),
      resources: res.length,
      paints,
    };
  });
  await page.close();
  return { label, url, wallMs, ...metrics };
}

async function sampleFps(page, durationMs) {
  return page.evaluate(async (ms) => {
    const frames = [];
    let last = performance.now();
    const start = last;
    await new Promise((resolve) => {
      function tick(now) {
        frames.push(now - last);
        last = now;
        if (now - start < ms) requestAnimationFrame(tick);
        else resolve();
      }
      requestAnimationFrame(tick);
    });
    const valid = frames.slice(1).filter((d) => d > 0);
    const total = valid.reduce((a, b) => a + b, 0);
    const sorted = [...valid].sort((a, b) => a - b);
    return {
      frames: valid.length,
      avgFps: Math.round((valid.length / (total / 1000)) * 10) / 10,
      p95FrameMs: Math.round(sorted[Math.floor(sorted.length * 0.95)]),
      worstFrameMs: Math.round(sorted[sorted.length - 1]),
    };
  }, durationMs);
}

async function measureEditorFps(browser, auth, viewMode) {
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  await ctx.addInitScript(
    ([token, user]) => {
      localStorage.setItem('smarthome_token', token);
      localStorage.setItem('smarthome_user', JSON.stringify(user));
    },
    [auth.access_token, auth.user],
  );
  const page = await ctx.newPage();
  await page.goto(`${PREVIEW}/editor`, { waitUntil: 'load', timeout: 60000 });
  await page.waitForTimeout(3000);

  if (viewMode === '3D') {
    const btn = page.getByText('3D 视图', { exact: false }).first();
    if (await btn.count()) {
      await btn.click().catch(() => {});
      await page.waitForTimeout(3000);
    }
  }

  const idle = await sampleFps(page, 3000);
  const box = await page.locator('canvas').first().boundingBox().catch(() => null);
  let dragFps = null;
  if (box) {
    const fpsPromise = sampleFps(page, 2500);
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    for (let i = 0; i < 30; i += 1) {
      await page.mouse.move(box.x + box.width / 2 + i * 8, box.y + box.height / 2 + i * 2);
      await page.waitForTimeout(25);
    }
    await page.mouse.up();
    dragFps = (await fpsPromise).avgFps;
  }

  const info = await page.evaluate(() => ({
    canvases: document.querySelectorAll('canvas').length,
    furnitureNodes: document.querySelectorAll(
      '[data-testid^="scene-object"], [data-object-id], .object-node',
    ).length,
  }));
  await ctx.close();
  return { viewMode, ...idle, dragFps, ...info };
}

(async () => {
  const auth = await login();
  if (fs.existsSync(PROFILE)) fs.rmSync(PROFILE, { recursive: true, force: true });
  const chrome = spawn(
    CHROME,
    [
      '--no-sandbox',
      '--no-first-run',
      '--disable-extensions',
      '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding',
      '--window-position=-2400,0',
      '--window-size=1366,768',
      `--remote-debugging-port=${PORT}`,
      `--user-data-dir=${PROFILE}`,
      'about:blank',
    ],
    { stdio: 'ignore' },
  );
  await waitPort();
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${PORT}`);
  const ctx = browser.contexts()[0];

  const result = {
    firstScreen: await measureFirstScreen(ctx, 'login', `${PREVIEW}/login`),
    fps2d: await measureEditorFps(browser, auth, '2D'),
    fps3d: await measureEditorFps(browser, auth, '3D'),
    at: new Date().toISOString(),
  };
  console.log(JSON.stringify(result, null, 2));
  await browser.close().catch(() => {});
  chrome.kill();
  process.exit(0);
})().catch((err) => {
  console.error('PERF FAILED', err && err.message);
  process.exit(1);
});

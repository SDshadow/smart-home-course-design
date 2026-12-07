import { expect, test } from '@playwright/test';

/**
 * Assist voice frontend — the Web Speech API is faked and the Assist API is
 * mocked in the browser so no microphone or FastAPI backend is needed.
 */

const conversation = {
  id: 7,
  title: '语音测试',
  context: {},
  createdAt: '2026-12-07T11:00:00',
  updatedAt: '2026-12-07T11:05:00',
};

function assistantMessage(id, text, payload) {
  return {
    id,
    role: 'assistant',
    text,
    payload,
    createdAt: '2026-12-07T11:06:00',
  };
}

test('recognizes speech, sends it to the Assist API and speaks the reply', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');

    class FakeRecognition {
      constructor() {
        this.lang = '';
        this.continuous = false;
        this.interimResults = false;
        window.__recognition = this;
      }

      start() {
        this.onstart?.();
        window.setTimeout(() => {
          const result = [{ transcript: '把客厅空调调到26度。' }];
          result.isFinal = true;
          this.onresult?.({ results: [result] });
          this.onend?.();
        }, 400);
      }

      stop() {
        this.onend?.();
      }

      abort() {}
    }

    window.SpeechRecognition = FakeRecognition;
    window.__spoken = [];
    class FakeUtterance {
      constructor(text) {
        this.text = text;
      }
    }
    Object.defineProperty(window, 'SpeechSynthesisUtterance', {
      configurable: true,
      value: FakeUtterance,
    });
    Object.defineProperty(window, 'speechSynthesis', {
      configurable: true,
      value: {
        cancel() {},
        speak(utterance) {
          window.__spoken.push(utterance.text);
        },
      },
    });
  });

  const threadMessages = [];
  const sentBodies = [];

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({
          json: {
            username: 'admin',
            role: 'admin',
            homeId: 1,
            permissions: ['view', 'control', 'edit', 'admin'],
          },
        });
      }
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      if (path === '/api/devices') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({ json: { rooms: [], outdoorTemp: 20 } });
      }
      if (path === '/api/assist/conversations' && request.method() === 'GET') {
        return route.fulfill({ json: { items: [conversation] } });
      }
      if (path === '/api/assist/conversations/7' && request.method() === 'GET') {
        return route.fulfill({ json: { ...conversation, messages: threadMessages } });
      }
      if (path === '/api/assist/conversations/7/messages' && request.method() === 'POST') {
        const body = request.postDataJSON();
        sentBodies.push(body);
        const isFollowUp = body.text === '调到24度';
        const reply = isFollowUp
          ? '好的，把客厅的空调目标温度调到 24℃'
          : '好的，把客厅的空调目标温度调到 26℃';
        const userMessage = {
          id: threadMessages.length + 1,
          role: 'user',
          text: body.text,
          payload: {},
          createdAt: '2026-12-07T11:07:00',
        };
        const replyMessage = assistantMessage(threadMessages.length + 2, reply, {
          hassIntent: { name: 'HassSetTemperature', service: 'climate.set_temperature' },
          usedContext: isFollowUp ? ['room', 'type'] : [],
          resolution: {
            requiresDisambiguation: false,
            candidates: [{ deviceId: 1, deviceName: '客厅空调', roomName: '客厅' }],
            rooms: ['客厅'],
            source: 'filter',
            reason: 'resolved',
          },
        });
        threadMessages.push(userMessage, replyMessage);
        return route.fulfill({
          json: {
            conversationId: 7,
            reply,
            parsed: { intent: { room: '客厅', type: 'ac' } },
            usedContext: isFollowUp ? ['room', 'type'] : [],
            followUp: isFollowUp,
            resolution: {},
            context: {},
            userMessage,
            assistantMessage: replyMessage,
            conversation,
          },
        });
      }
      return route.fulfill({ json: {} });
    },
  );

  await page.goto('/assist');
  await expect(page.getByTestId('assist-page')).toBeVisible();
  await expect(page.getByTestId('conversation-7')).toBeVisible();
  await expect(page.getByTestId('voice-status')).toHaveText('语音就绪');

  await page.getByTestId('voice-mic').click();
  await expect(page.getByTestId('voice-mic')).toHaveClass(/listening/);

  // Recognized text is normalized (trailing “。” removed) before sending.
  await expect(page.getByTestId('assist-thread').getByText('把客厅空调调到26度')).toBeVisible();
  await expect(page.getByText('好的，把客厅的空调目标温度调到 26℃')).toBeVisible();
  await expect(page.getByTestId('assist-intent').first()).toHaveText(
    'HassSetTemperature · climate.set_temperature',
  );
  await expect.poll(() => sentBodies.length).toBe(1);
  expect(sentBodies[0]).toEqual({ text: '把客厅空调调到26度' });
  await expect
    .poll(() => page.evaluate(() => window.__spoken))
    .toEqual(['好的，把客厅的空调目标温度调到 26℃']);

  // Follow-up reuses the persisted room/type context.
  await page.getByTestId('assist-input').fill('调到24度');
  await page.getByTestId('assist-input').press('Enter');
  await expect(page.getByText('好的，把客厅的空调目标温度调到 24℃')).toBeVisible();
  await expect(page.getByText('沿用了上一轮上下文')).toBeVisible();
  expect(sentBodies[1]).toEqual({ text: '调到24度' });
});

test('creates a conversation on the first text message', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
  });

  let detailLoads = 0;
  let createCalls = 0;

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({ json: { username: 'admin', role: 'admin', homeId: 1 } });
      }
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      if (path === '/api/devices') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({ json: { rooms: [], outdoorTemp: 20 } });
      }
      if (path === '/api/assist/conversations' && request.method() === 'GET') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/assist/conversations' && request.method() === 'POST') {
        createCalls += 1;
        return route.fulfill({
          json: { ...conversation, id: 9, title: request.postDataJSON().title },
        });
      }
      if (path === '/api/assist/conversations/9' && request.method() === 'GET') {
        detailLoads += 1;
        return route.fulfill({ json: { ...conversation, id: 9, messages: [] } });
      }
      if (path === '/api/assist/conversations/9/messages' && request.method() === 'POST') {
        const body = request.postDataJSON();
        return route.fulfill({
          json: {
            conversationId: 9,
            reply: '好的，打开主卧的灯光',
            parsed: {},
            usedContext: [],
            followUp: false,
            resolution: {},
            context: {},
            userMessage: {
              id: 1,
              role: 'user',
              text: body.text,
              payload: {},
              createdAt: '2026-12-07T11:07:00',
            },
            assistantMessage: assistantMessage(2, '好的，打开主卧的灯光', {}),
            conversation: { ...conversation, id: 9 },
          },
        });
      }
      return route.fulfill({ json: {} });
    },
  );

  await page.goto('/assist');
  await expect(page.getByText('还没有对话，说出第一条指令即可创建。')).toBeVisible();
  await expect(page.getByText('点击话筒开始说话，或输入文字指令。')).toBeVisible();

  await page.getByTestId('assist-input').fill('打开主卧灯');
  await page.getByTestId('assist-send').click();

  await expect(page.getByTestId('conversation-9')).toBeVisible();
  await expect(page.getByText('好的，打开主卧的灯光')).toBeVisible();
  await expect.poll(() => createCalls).toBe(1);
  expect(detailLoads).toBe(0);
});

test('falls back to text input when Web Speech is unavailable', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('smarthome_token', 'test-token');
    delete window.SpeechRecognition;
    delete window.webkitSpeechRecognition;
  });

  await page.route(
    (url) => url.pathname.startsWith('/api/'),
    (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;

      if (path === '/api/auth/me') {
        return route.fulfill({
          json: { username: 'guest', role: 'guest', homeId: 1, permissions: ['view'] },
        });
      }
      if (path === '/api/notifications') {
        return route.fulfill({ json: { items: [], unread: 0 } });
      }
      if (path === '/api/devices') {
        return route.fulfill({ json: { items: [] } });
      }
      if (path === '/api/env/latest') {
        return route.fulfill({ json: { rooms: [], outdoorTemp: 20 } });
      }
      if (path === '/api/assist/conversations' && request.method() === 'GET') {
        return route.fulfill({ json: { items: [conversation] } });
      }
      if (path === '/api/assist/conversations/7' && request.method() === 'GET') {
        return route.fulfill({ json: { ...conversation, messages: [] } });
      }
      if (path === '/api/assist/conversations/7/messages' && request.method() === 'POST') {
        const body = request.postDataJSON();
        return route.fulfill({
          json: {
            conversationId: 7,
            reply: `已理解：${body.text}`,
            parsed: {},
            usedContext: [],
            followUp: false,
            resolution: {},
            context: {},
            userMessage: {
              id: 1,
              role: 'user',
              text: body.text,
              payload: {},
              createdAt: '2026-12-07T11:07:00',
            },
            assistantMessage: assistantMessage(2, `已理解：${body.text}`, {}),
            conversation,
          },
        });
      }
      return route.fulfill({ json: {} });
    },
  );

  await page.goto('/assist');
  await expect(page.getByTestId('voice-hint')).toHaveText(
    '当前浏览器不支持语音识别，请使用文字输入。',
  );
  await expect(page.getByTestId('voice-mic')).toBeDisabled();
  await expect(page.getByTestId('voice-status')).toHaveText('仅文字输入');

  await page.getByTestId('assist-input').fill('打开主卧灯');
  await page.getByTestId('assist-send').click();
  await expect(page.getByText('已理解：打开主卧灯')).toBeVisible();
});

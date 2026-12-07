const TOKEN_KEY = 'smarthome_token';
const USER_KEY = 'smarthome_user';
const REQUEST_TIMEOUT_MS = 8000;

export class ApiError extends Error {
  constructor(status, detail, code) {
    super(detail || `请求失败 (${status})`);
    this.status = status;
    this.detail = detail;
    this.code = code;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  } catch {
    return null;
  }
}

export function setStoredUser(user) {
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  else localStorage.removeItem(USER_KEY);
}

/**
 * 为请求附加 8 秒超时；现代浏览器优先用 AbortSignal.timeout/any，
 * 不支持时回退到 AbortController + setTimeout。
 */
function createTimeoutSignal(externalSignal, timeoutMs = REQUEST_TIMEOUT_MS) {
  const hasTimeout = typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function';
  const hasAny = typeof AbortSignal !== 'undefined' && typeof AbortSignal.any === 'function';

  if (!externalSignal && hasTimeout) {
    return {
      signal: AbortSignal.timeout(timeoutMs),
      timedOut: () => false,
      cleanup: () => {},
    };
  }

  if (externalSignal && hasTimeout && hasAny) {
    return {
      signal: AbortSignal.any([externalSignal, AbortSignal.timeout(timeoutMs)]),
      timedOut: () => false,
      cleanup: () => {},
    };
  }

  if (typeof AbortController === 'undefined') {
    return { signal: externalSignal, timedOut: () => false, cleanup: () => {} };
  }

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const onAbort = () => controller.abort();

  if (externalSignal) {
    if (externalSignal.aborted) controller.abort();
    else externalSignal.addEventListener('abort', onAbort, { once: true });
  }

  return {
    signal: controller.signal,
    timedOut: () => timedOut,
    cleanup: () => {
      clearTimeout(timer);
      if (externalSignal) externalSignal.removeEventListener('abort', onAbort);
    },
  };
}

function timeoutError() {
  return new ApiError(0, '请求超时，请检查后端是否在运行', 'TIMEOUT');
}

async function perform(path, { method = 'GET', body, auth = true, signal: externalSignal } = {}, mode = 'json') {
  const timeout = createTimeoutSignal(externalSignal);
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let receivedResponse = false;

  try {
    const response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: timeout.signal,
    });
    receivedResponse = true;

    if (!response.ok) {
      let detail = '';
      let code = '';
      try {
        const data = await response.json();
        detail = data.detail || data.message || '';
        code = data.code || '';
      } catch {
        detail = response.statusText;
      }
      if (response.status === 401 && auth) {
        setToken(null);
        setStoredUser(null);
        window.dispatchEvent(new Event('smarthome:unauthorized'));
      }
      throw new ApiError(response.status, detail, code);
    }

    if (response.status === 204) return null;
    if (mode === 'blob') return await response.blob();
    return await response.json();
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (timeout.timedOut() || error?.name === 'TimeoutError') throw timeoutError();
    if (error?.name === 'AbortError') {
      if (externalSignal?.aborted) throw error;
      throw timeoutError();
    }
    if (receivedResponse) {
      throw new ApiError(0, '后端返回了无法解析的数据，请检查接口响应格式', 'PARSE');
    }
    throw new ApiError(0, '无法连接后端，请检查网络或后端服务是否已启动', 'NETWORK');
  } finally {
    timeout.cleanup();
  }
}

export async function api(path, options) {
  return perform(path, options, 'json');
}

export async function apiBlob(path, options) {
  return perform(path, options, 'blob');
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function wsUrl() {
  const token = getToken();
  if (!token) return null;
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}/ws/state?token=${encodeURIComponent(token)}`;
}

export function formatTime(value) {
  if (!value) return '--';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '--';
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

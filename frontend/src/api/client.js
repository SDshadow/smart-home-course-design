const TOKEN_KEY = 'smarthome_token';
const USER_KEY = 'smarthome_user';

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

function isRawBody(body) {
  if (body === undefined || body === null) return false;
  if (typeof Blob !== 'undefined' && body instanceof Blob) return true;
  if (typeof FormData !== 'undefined' && body instanceof FormData) return true;
  if (body instanceof ArrayBuffer) return true;
  return typeof ArrayBuffer !== 'undefined' && ArrayBuffer.isView(body);
}

async function request(path, { method = 'GET', body, auth = true, signal } = {}) {
  const headers = {};
  const raw = isRawBody(body);
  if (body !== undefined && !raw) headers['Content-Type'] = 'application/json';
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : raw ? body : JSON.stringify(body),
    signal,
  });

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

  return response;
}

export async function api(path, options) {
  const response = await request(path, options);
  if (response.status === 204) return null;
  return response.json();
}

// 导出类接口返回文件流（如 CSV）时使用，保持服务端原始字节与 BOM。
export async function apiBlob(path, options) {
  const response = await request(path, options);
  return response.blob();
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

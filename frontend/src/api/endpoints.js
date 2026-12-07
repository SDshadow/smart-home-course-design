import { api, apiBlob, downloadBlob } from './client';

export const authApi = {
  login: (username, password) =>
    api('/auth/login', { method: 'POST', body: { username, password }, auth: false }),
  me: () => api('/auth/me'),
};

export const catalogApi = {
  rooms: () => api('/rooms'),
  types: () => api('/furniture-types'),
  createType: (payload) => api('/furniture-types', { method: 'POST', body: payload }),
  furniture: (params = {}) => {
    const query = new URLSearchParams();
    if (params.roomId) query.set('room_id', params.roomId);
    if (params.category) query.set('category', params.category);
    if (params.q) query.set('q', params.q);
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/furniture${suffix}`);
  },
  exportItems: async (format = 'json') => {
    if (format === 'csv') {
      const blob = await apiBlob('/furniture/export?format=csv');
      downloadBlob(blob, 'furniture.csv');
      return { downloaded: true, format: 'csv' };
    }
    return api('/furniture/export?format=json');
  },
  importItems: (items, mode = 'merge') =>
    api('/furniture/import', { method: 'POST', body: { items, mode } }),
};

export const floorplanApi = {
  get: () => api('/floorplan'),
  save: (revision, data) => api('/floorplan', { method: 'PUT', body: { revision, data } }),
  addObject: (obj) => api('/furniture', { method: 'POST', body: obj }),
  patchObject: (objectId, updates) =>
    api(`/furniture/${objectId}`, { method: 'PUT', body: { updates } }),
  deleteObject: (objectId) => api(`/furniture/${objectId}`, { method: 'DELETE' }),
};

export const deviceApi = {
  list: (params = {}) => {
    const query = new URLSearchParams();
    if (params.roomId) query.set('room_id', params.roomId);
    if (params.typeKey) query.set('type_key', params.typeKey);
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/devices${suffix}`);
  },
  command: (deviceId, capability, value, requestId) =>
    api(`/devices/${deviceId}/commands`, {
      method: 'POST',
      body: { capability, value, requestId },
    }),
  logs: (deviceId, limit = 100) => api(`/devices/${deviceId}/state-logs?limit=${limit}`),
  history: (deviceId, capability, limit = 200) =>
    api(`/devices/${deviceId}/history?capability=${encodeURIComponent(capability)}&limit=${limit}`),
  commands: (deviceId, limit = 20) => api(`/devices/${deviceId}/commands?limit=${limit}`),
};

export const sceneApi = {
  list: () => api('/scenes'),
  create: (scene) => api('/scenes', { method: 'POST', body: scene }),
  run: (sceneId) => api(`/scenes/${sceneId}/run`, { method: 'POST' }),
  runDetail: (runId) => api(`/scenes/runs/${runId}`),
  toggle: (sceneId, enabled) =>
    api(`/scenes/${sceneId}/enabled`, { method: 'PUT', body: { enabled } }),
};

export const envApi = {
  latest: () => api('/env/latest'),
  history: (roomId, limit = 100) =>
    api(`/env/history?${roomId ? `room_id=${roomId}&` : ''}limit=${limit}`),
  simulate: (payload) => api('/env/simulate', { method: 'POST', body: payload }),
};

export const automationApi = {
  list: () => api('/automations'),
  toggle: (ruleId, enabled) =>
    api(`/automations/${ruleId}`, { method: 'PUT', body: { enabled } }),
  settings: () => api('/settings'),
  decisions: (limit = 20) => api(`/automations/decisions?limit=${limit}`),
  updateSetting: (key, value) => api(`/settings/${key}`, { method: 'PUT', body: { value } }),
};

export const nlApi = {
  parse: (text, room) => api('/nl/parse', { method: 'POST', body: { text, room } }),
  execute: (text, confirm = false, room) =>
    api('/nl/execute', { method: 'POST', body: { text, execute: true, confirm, room } }),
};

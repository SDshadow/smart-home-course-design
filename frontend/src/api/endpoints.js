import { api, apiBlob } from './client';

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
  exportItems: (format = 'json') =>
    apiBlob(`/furniture/export?format=${encodeURIComponent(format)}`),
  importItems: (items, mode = 'merge') =>
    api('/furniture/import', { method: 'POST', body: { items, mode } }),
  importCsv: (content, mode = 'merge') =>
    api('/furniture/import/csv', { method: 'POST', body: { content, mode } }),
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
  updateSetting: (key, value) => api(`/settings/${key}`, { method: 'PUT', body: { value } }),
};

export const entityApi = {
  list: (params = {}) => {
    const query = new URLSearchParams();
    if (params.domain) query.set('domain', params.domain);
    if (params.areaId) query.set('area_id', params.areaId);
    if (params.deviceId) query.set('device_id', params.deviceId);
    if (params.q) query.set('q', params.q);
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/entities${suffix}`);
  },
  get: (entityId) => api(`/entities/${encodeURIComponent(entityId)}`),
  command: (entityId, service, data = {}) =>
    api(`/entities/${encodeURIComponent(entityId)}/commands`, {
      method: 'POST',
      body: { service, data },
    }),
  history: (entityId, limit = 200) =>
    api(`/entities/${encodeURIComponent(entityId)}/history?limit=${limit}`),
  statistics: (entityId, hours = 24, bucketMinutes = 5) =>
    api(
      `/entities/${encodeURIComponent(entityId)}/statistics?hours=${hours}&bucket_minutes=${bucketMinutes}`,
    ),
  mqttStatus: () => api('/integrations/mqtt/status'),
};

export const serviceApi = {
  list: () => api('/services'),
  call: (domain, service, target, data = {}) =>
    api(`/services/${encodeURIComponent(domain)}/${encodeURIComponent(service)}`, {
      method: 'POST',
      body: { target, data },
    }),
};

export const stateApi = {
  list: (entityIds = []) => {
    const query = new URLSearchParams();
    entityIds.forEach((entityId) => query.append('entity_id', entityId));
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/states${suffix}`);
  },
};

export const registryApi = {
  areas: () => api('/config/areas'),
  devices: (params = {}) => {
    const query = new URLSearchParams();
    if (params.areaId) query.set('area_id', params.areaId);
    if (params.platform) query.set('platform', params.platform);
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/config/devices${suffix}`);
  },
  entities: (params = {}) => {
    const query = new URLSearchParams();
    if (params.domain) query.set('domain', params.domain);
    if (params.areaId) query.set('area_id', params.areaId);
    if (params.deviceId) query.set('device_id', params.deviceId);
    if (params.platform) query.set('platform', params.platform);
    const suffix = query.toString() ? `?${query}` : '';
    return api(`/config/entities${suffix}`);
  },
};

export const integrationApi = {
  status: () => api('/integrations/mqtt/status'),
  topics: () => api('/integrations/mqtt/topics'),
  reconnect: () => api('/integrations/mqtt/reconnect', { method: 'POST' }),
  republish: () => api('/integrations/mqtt/republish', { method: 'POST' }),
};

export const automationV2Api = {
  list: () => api('/automation'),
  status: () => api('/automation/status'),
  create: (payload) => api('/automation', { method: 'POST', body: payload }),
  update: (automationId, payload) =>
    api(`/automation/${automationId}`, { method: 'PUT', body: payload }),
  remove: (automationId) => api(`/automation/${automationId}`, { method: 'DELETE' }),
  run: (automationId) => api(`/automation/${automationId}/run`, { method: 'POST' }),
  runs: (automationId) => api(`/automation/${automationId}/runs`),
  runDetail: (runId) => api(`/automation/runs/${runId}`),
};

export const logbookApi = {
  list: (hours = 24, limit = 200) => api(`/logbook?hours=${hours}&limit=${limit}`),
};

export const notificationApi = {
  list: (limit = 50, unreadOnly = false) =>
    api(`/notifications?limit=${limit}&unread_only=${unreadOnly}`),
  markRead: (notificationId) =>
    api(`/notifications/${notificationId}/read`, { method: 'POST' }),
  markAllRead: () => api('/notifications/read-all', { method: 'POST' }),
};

export const dashboardApi = {
  layout: () => api('/dashboard/layout'),
  saveLayout: (data) => api('/dashboard/layout', { method: 'PUT', body: { data } }),
};

export const backupApi = {
  export: () => api('/backup/export'),
  restore: (data) => api('/backup/restore', { method: 'POST', body: { data } }),
  snapshots: () => api('/backup/snapshots'),
  createSnapshot: (label = '手动快照') =>
    api('/backup/snapshots', { method: 'POST', body: { label } }),
  restoreSnapshot: (snapshotId) =>
    api(`/backup/snapshots/${snapshotId}/restore`, { method: 'POST' }),
  removeSnapshot: (snapshotId) =>
    api(`/backup/snapshots/${snapshotId}`, { method: 'DELETE' }),
};

export const auditApi = {
  actions: () => api('/audit/actions'),
  list: ({ hours = 24, actor = '', action = '', target = '', limit = 50, offset = 0 } = {}) => {
    const query = new URLSearchParams({
      hours: String(hours),
      limit: String(limit),
      offset: String(offset),
    });
    if (actor) query.set('actor', actor);
    if (action) query.set('action', action);
    if (target) query.set('target', target);
    return api(`/audit?${query.toString()}`);
  },
};

export const assistApi = {
  conversations: () => api('/assist/conversations'),
  createConversation: (title = '新的对话') =>
    api('/assist/conversations', { method: 'POST', body: { title } }),
  conversation: (conversationId) => api(`/assist/conversations/${conversationId}`),
  sendMessage: (conversationId, text, room) =>
    api(`/assist/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: room ? { text, room } : { text },
    }),
  aliases: () => api('/assist/aliases'),
};

export const nlApi = {
  parse: (text, room) => api('/nl/parse', { method: 'POST', body: { text, room } }),
  execute: (text, confirm = false, room, confirmToken) =>
    api('/nl/execute', {
      method: 'POST',
      body: {
        text,
        execute: true,
        confirm,
        room,
        ...(confirmToken ? { confirmToken } : {}),
      },
    }),
};

export const speechApi = {
  status: () => api('/speech/status'),
  transcribe: (blob) => api('/speech/transcribe', { method: 'POST', body: blob }),
};

export const vacuumApi = {
  state: () => api('/vacuum/state'),
  start: (speed) => api('/vacuum/start', { method: 'POST', body: speed ? { speed } : {} }),
  pause: () => api('/vacuum/pause', { method: 'POST' }),
  resume: () => api('/vacuum/resume', { method: 'POST' }),
  dock: () => api('/vacuum/dock', { method: 'POST' }),
  route: () => api('/vacuum/route'),
  importRoute: (payload) => api('/vacuum/route', { method: 'PUT', body: payload }),
  clearRoute: () => api('/vacuum/route', { method: 'DELETE' }),
};

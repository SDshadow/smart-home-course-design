import { create } from 'zustand';

import { deviceApi, envApi } from '../api/endpoints';

const indexDevices = (items, previous = {}) => {
  const byId = {};
  const byObjectId = {};
  for (const device of items || []) {
    const prior = previous[device.id];
    const merged = {
      ...prior,
      ...device,
      entities: device.entities ?? prior?.entities ?? [],
    };
    byId[merged.id] = merged;
    if (merged.objectId) byObjectId[merged.objectId] = merged;
  }
  return { byId, byObjectId };
};

const mergeEnv = (state, room) => {
  const key = room.roomId ?? room.roomName;
  if (key === undefined || key === null) return state.envByRoom;
  return { ...state.envByRoom, [key]: { ...(state.envByRoom[key] || {}), ...room } };
};

export const useDeviceStore = create((set, get) => ({
  byId: {},
  byObjectId: {},
  envByRoom: {},
  connected: false,
  lastCommand: null,
  sceneEvents: [],
  automationEvents: [],
  notifications: [],
  unreadNotifications: 0,
  lastScene: null,

  applyDevices: (items) => set((state) => indexDevices(items, state.byId)),

  applyState: (deviceId, nextState) =>
    set((state) => {
      const existing = state.byId[deviceId];
      if (!existing) return state;
      const next = { ...existing, state: nextState };
      const byId = { ...state.byId, [deviceId]: next };
      const byObjectId = { ...state.byObjectId };
      if (next.objectId) byObjectId[next.objectId] = next;
      return { ...state, byId, byObjectId };
    }),

  fetchAll: async () => {
    try {
      const [devices, env] = await Promise.all([deviceApi.list(), envApi.latest()]);
      const envByRoom = {};
      for (const room of env.rooms || []) envByRoom[room.roomId] = room;
      set({
        ...indexDevices(devices.items),
        envByRoom,
        outdoorTemp: env.outdoorTemp,
      });
    } catch {
      /* offline is surfaced through the connection indicator */
    }
  },

  setConnected: (connected) => set({ connected }),

  handleEvent: (message) => {
    if (!message || !message.type) return;

    if (message.type === 'snapshot') {
      const envByRoom = {};
      for (const room of message.env || []) envByRoom[room.roomId] = room;
      set({
        ...indexDevices(message.devices, get().byId),
        envByRoom,
        outdoorTemp: message.env?.[0]?.outdoorTemp,
        connected: true,
      });
      return;
    }

    if (message.type === 'device.state') {
      const state = get();
      const existing = state.byId[message.deviceId];
      const next = {
        ...(existing || { id: message.deviceId }),
        id: message.deviceId,
        objectId: message.objectId ?? existing?.objectId,
        state: message.state,
        online: message.online,
        reportedAt: message.reportedAt,
      };
      const byId = { ...state.byId, [message.deviceId]: next };
      const byObjectId = { ...state.byObjectId };
      if (next.objectId) byObjectId[next.objectId] = next;
      set({ byId, byObjectId });
      return;
    }

    if (message.type === 'device.availability') {
      const state = get();
      const existing = state.byId[message.deviceId];
      if (!existing) return;
      const next = {
        ...existing,
        online: message.online,
        reportedAt: message.reportedAt ?? existing.reportedAt,
      };
      set({ byId: { ...state.byId, [message.deviceId]: next } });
      return;
    }

    if (message.type === 'env.latest') {
      set((state) => ({
        ...state,
        envByRoom: mergeEnv(state, message),
        outdoorTemp: message.outdoorTemp ?? state.outdoorTemp,
      }));
      return;
    }

    if (message.type === 'command.result') {
      set({ lastCommand: message });
      return;
    }

    if (message.type === 'scene.progress') {
      set((state) => ({
        lastScene: message,
        sceneEvents: [...state.sceneEvents, message].slice(-40),
      }));
      return;
    }

    if (message.type === 'automation.event' || message.type === 'automation.summary') {
      set((state) => ({
        automationEvents: [message, ...state.automationEvents].slice(0, 20),
      }));
      return;
    }

    if (message.type === 'notification') {
      set((state) => ({
        unreadNotifications: state.unreadNotifications + 1,
        notifications: [
          {
            id: message.id ?? `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
            title: message.title || '通知',
            message: message.message || '',
            ts: message.createdAt || new Date().toISOString(),
          },
          ...state.notifications,
        ].slice(0, 10),
      }));
    }
  },

  setUnreadNotifications: (count) =>
    set({ unreadNotifications: Math.max(0, Number(count) || 0) }),

  dismissNotification: (id) =>
    set((state) => ({ notifications: state.notifications.filter((item) => item.id !== id) })),

  resetSceneEvents: () => set({ sceneEvents: [], lastScene: null }),
}));

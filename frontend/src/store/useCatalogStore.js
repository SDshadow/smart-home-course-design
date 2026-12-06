import { create } from 'zustand';

import { catalogApi } from '../api/endpoints';

export const useCatalogStore = create((set, get) => ({
  types: [],
  rooms: [],
  loading: false,
  loaded: false,
  error: '',

  load: async (force = false) => {
    if (get().loading || (get().loaded && !force)) return;
    set({ loading: true, error: '' });
    try {
      const [types, rooms] = await Promise.all([catalogApi.types(), catalogApi.rooms()]);
      set({ types, rooms, loading: false, loaded: true });
    } catch (error) {
      set({ loading: false, error: error.detail || '类型库加载失败' });
    }
  },
}));

import { create } from 'zustand';

import { authApi } from '../api/endpoints';
import { getStoredUser, getToken, setStoredUser, setToken } from '../api/client';

export const useAuthStore = create((set) => ({
  token: getToken(),
  user: getStoredUser(),
  loading: false,
  error: '',

  login: async (username, password) => {
    set({ loading: true, error: '' });
    try {
      const data = await authApi.login(username, password);
      setToken(data.access_token);
      setStoredUser(data.user);
      set({ token: data.access_token, user: data.user, loading: false });
      return data.user;
    } catch (error) {
      set({ loading: false, error: error.detail || '登录失败' });
      throw error;
    }
  },

  refreshMe: async () => {
    if (!getToken()) return;
    try {
      const user = await authApi.me();
      setStoredUser(user);
      set({ user, token: getToken() });
    } catch {
      /* 401 is handled by the api client */
    }
  },

  logout: () => {
    setToken(null);
    setStoredUser(null);
    set({ token: null, user: null, error: '' });
  },
}));

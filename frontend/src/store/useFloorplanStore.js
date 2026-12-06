import { create } from 'zustand';

export const useFloorplanStore = create((set) => ({
  revision: 0,
  status: 'loading', // loading | synced | saving | error | conflict
  message: '',
  lastSavedAt: null,

  setRevision: (revision) => set({ revision }),
  setStatus: (status, message = '') => set({ status, message }),
  setSaved: (revision) =>
    set({ revision, status: 'synced', message: '', lastSavedAt: new Date().toISOString() }),
  setError: (message) => set({ status: 'error', message }),
}));

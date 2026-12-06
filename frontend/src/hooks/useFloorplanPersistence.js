import { useEffect, useRef } from 'react';

import { floorplanApi } from '../api/endpoints';
import { useDesignStore } from '../store/useDesignStore';
import { useDeviceStore } from '../store/useDeviceStore';
import { useFloorplanStore } from '../store/useFloorplanStore';

const SAVE_DELAY_MS = 600;

/**
 * Bridges the Home3D design store to the server:
 *  - load the floor plan once on mount
 *  - debounce every design mutation into PUT /api/floorplan
 *  - write server revision back, and refresh the device projection
 */
export function useFloorplanPersistence() {
  const hydrated = useRef(false);
  const revision = useRef(0);
  const timer = useRef(null);
  const inFlight = useRef(false);
  const dirty = useRef(false);

  useEffect(() => {
    let cancelled = false;

    const load = async () => {
      try {
        const data = await floorplanApi.get();
        if (cancelled) return;
        revision.current = data.revision ?? 0;
        useFloorplanStore.getState().setRevision(data.revision ?? 0);
        useDesignStore.getState().setObjects(data.data?.objects || []);
        hydrated.current = true;
        useFloorplanStore.getState().setStatus('synced');
      } catch (error) {
        if (!cancelled) {
          useFloorplanStore.getState().setError(error.detail || '户型加载失败');
        }
      }
    };

    const flush = async () => {
      if (inFlight.current) {
        dirty.current = true;
        return;
      }
      if (!hydrated.current) return;
      inFlight.current = true;
      dirty.current = false;
      useFloorplanStore.getState().setStatus('saving');
      const objects = useDesignStore.getState().objects;
      try {
        const result = await floorplanApi.save(revision.current, { version: 1, objects });
        revision.current = result.revision;
        useFloorplanStore.getState().setSaved(result.revision);
        if (result.devices) useDeviceStore.getState().applyDevices(result.devices);
      } catch (error) {
        if (error.status === 409) {
          useFloorplanStore.getState().setStatus('conflict', '服务端已更新，正在重新加载');
          try {
            const data = await floorplanApi.get();
            revision.current = data.revision ?? 0;
            useDesignStore.getState().setObjects(data.data?.objects || []);
            useFloorplanStore.getState().setStatus('synced', '已加载最新版本');
          } catch {
            useFloorplanStore.getState().setError('版本冲突后重新加载失败');
          }
        } else {
          useFloorplanStore.getState().setError(error.detail || '保存失败');
        }
      } finally {
        inFlight.current = false;
        if (dirty.current) {
          dirty.current = false;
          flush();
        }
      }
    };

    const schedule = () => {
      if (!hydrated.current) return;
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(flush, SAVE_DELAY_MS);
    };

    load();

    const unsubscribe = useDesignStore.subscribe((state, previous) => {
      if (state.objects !== previous.objects) schedule();
    });

    const onPageHide = () => {
      if (timer.current) {
        window.clearTimeout(timer.current);
        flush();
      }
    };
    window.addEventListener('pagehide', onPageHide);

    return () => {
      cancelled = true;
      unsubscribe();
      window.removeEventListener('pagehide', onPageHide);
      window.clearTimeout(timer.current);
    };
  }, []);
}

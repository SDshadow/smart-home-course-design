import { useDeviceStore } from '../store/useDeviceStore';
import { wsUrl } from './client';

let socket = null;
let reconnectTimer = null;
let attempts = 0;
let manualClose = false;

export function connectStateSocket() {
  const url = wsUrl();
  if (!url) return;
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    return;
  }

  manualClose = false;
  socket = new WebSocket(url);

  socket.onopen = () => {
    attempts = 0;
    useDeviceStore.getState().setConnected(true);
  };

  socket.onmessage = (event) => {
    try {
      const message = JSON.parse(event.data);
      useDeviceStore.getState().handleEvent(message);
    } catch {
      /* ignore malformed frames */
    }
  };

  socket.onclose = () => {
    useDeviceStore.getState().setConnected(false);
    if (manualClose) return;
    attempts += 1;
    const delay = Math.min(1000 * 2 ** Math.min(attempts, 4), 10000);
    reconnectTimer = window.setTimeout(connectStateSocket, delay);
  };

  socket.onerror = () => {
    socket?.close();
  };
}

export function disconnectStateSocket() {
  manualClose = true;
  window.clearTimeout(reconnectTimer);
  socket?.close();
  socket = null;
  useDeviceStore.getState().setConnected(false);
}

import React, { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';

import Editor from './pages/Editor';
import Devices from './pages/Devices';
import DeviceDetail from './pages/DeviceDetail';
import Areas from './pages/Areas';
import View3D from './pages/View3D';
import Entities from './pages/Entities';
import EntityDetail from './pages/EntityDetail';
import Automations from './pages/Automations';
import Audit from './pages/Audit';
import Assist from './pages/Assist';
import Dashboard from './pages/Dashboard';
import Logbook from './pages/Logbook';
import Notifications from './pages/Notifications';
import Environment from './pages/Environment';
import Integrations from './pages/Integrations';
import Login from './pages/Login';
import Scenes from './pages/Scenes';
import Settings from './pages/Settings';
import NotificationToasts from './components/layout/NotificationToasts';
import CommandPalette from './components/layout/CommandPalette';
import { connectStateSocket, disconnectStateSocket } from './api/ws';
import { notificationApi } from './api/endpoints';
import { useAuthStore } from './store/useAuthStore';
import { useDeviceStore } from './store/useDeviceStore';
import './smart.css';

function RequireAuth({ children }) {
  const token = useAuthStore((state) => state.token);
  const location = useLocation();
  if (!token) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return children;
}

function AppSync() {
  const token = useAuthStore((state) => state.token);
  const logout = useAuthStore((state) => state.logout);
  const refreshMe = useAuthStore((state) => state.refreshMe);
  const navigate = useNavigate();

  useEffect(() => {
    const onUnauthorized = () => {
      logout();
      navigate('/login', { replace: true });
    };
    window.addEventListener('smarthome:unauthorized', onUnauthorized);
    return () => window.removeEventListener('smarthome:unauthorized', onUnauthorized);
  }, [logout, navigate]);

  useEffect(() => {
    if (!token) {
      disconnectStateSocket();
      return undefined;
    }
    refreshMe();
    connectStateSocket();
    useDeviceStore.getState().fetchAll();
    notificationApi
      .list(1)
      .then((data) => useDeviceStore.getState().setUnreadNotifications(data.unread))
      .catch(() => {});
  }, [token, refreshMe]);

  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <AppSync />
      <NotificationToasts />
      <CommandPalette />
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/editor"
          element={
            <RequireAuth>
              <Editor />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboard"
          element={
            <RequireAuth>
              <Dashboard />
            </RequireAuth>
          }
        />
        <Route
          path="/devices"
          element={
            <RequireAuth>
              <Devices />
            </RequireAuth>
          }
        />
        <Route
          path="/devices/:deviceId"
          element={
            <RequireAuth>
              <DeviceDetail />
            </RequireAuth>
          }
        />
        <Route
          path="/view3d"
          element={
            <RequireAuth>
              <View3D />
            </RequireAuth>
          }
        />
        <Route
          path="/areas"
          element={
            <RequireAuth>
              <Areas />
            </RequireAuth>
          }
        />
        <Route
          path="/assist"
          element={
            <RequireAuth>
              <Assist />
            </RequireAuth>
          }
        />
        <Route
          path="/entities"
          element={
            <RequireAuth>
              <Entities />
            </RequireAuth>
          }
        />
        <Route
          path="/entities/:entityId"
          element={
            <RequireAuth>
              <EntityDetail />
            </RequireAuth>
          }
        />
        <Route
          path="/automations"
          element={
            <RequireAuth>
              <Automations />
            </RequireAuth>
          }
        />
        <Route
          path="/logbook"
          element={
            <RequireAuth>
              <Logbook />
            </RequireAuth>
          }
        />
        <Route
          path="/notifications"
          element={
            <RequireAuth>
              <Notifications />
            </RequireAuth>
          }
        />
        <Route
          path="/audit"
          element={
            <RequireAuth>
              <Audit />
            </RequireAuth>
          }
        />
        <Route
          path="/scenes"
          element={
            <RequireAuth>
              <Scenes />
            </RequireAuth>
          }
        />
        <Route
          path="/environment"
          element={
            <RequireAuth>
              <Environment />
            </RequireAuth>
          }
        />
        <Route
          path="/integrations"
          element={
            <RequireAuth>
              <Integrations />
            </RequireAuth>
          }
        />
        <Route
          path="/settings"
          element={
            <RequireAuth>
              <Settings />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to="/editor" replace />} />
      </Routes>
    </BrowserRouter>
  );
}


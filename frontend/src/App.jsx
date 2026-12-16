import React, { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';

const Editor = lazy(() => import('./pages/Editor'));
const Devices = lazy(() => import('./pages/Devices'));
const DeviceDetail = lazy(() => import('./pages/DeviceDetail'));
const View3D = lazy(() => import('./pages/View3D'));
const Entities = lazy(() => import('./pages/Entities'));
const EntityDetail = lazy(() => import('./pages/EntityDetail'));
const Linkage = lazy(() => import('./pages/Linkage'));
const Audit = lazy(() => import('./pages/Audit'));
const Assist = lazy(() => import('./pages/Assist'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Logbook = lazy(() => import('./pages/Logbook'));
const Notifications = lazy(() => import('./pages/Notifications'));
const Environment = lazy(() => import('./pages/Environment'));
const Integrations = lazy(() => import('./pages/Integrations'));
const Login = lazy(() => import('./pages/Login'));
const Settings = lazy(() => import('./pages/Settings'));
const Vacuum = lazy(() => import('./pages/Vacuum'));

import NotificationToasts from './components/layout/NotificationToasts';
import CommandPalette from './components/layout/CommandPalette';
import LensAtmosphere from './components/lens/LensAtmosphere';
import { connectStateSocket, disconnectStateSocket } from './api/ws';
import { notificationApi } from './api/endpoints';
import { useAuthStore } from './store/useAuthStore';
import { useDeviceStore } from './store/useDeviceStore';
import './smart.css';
import './lens-motion.css';
import './overview.css';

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
      <LensAtmosphere />
      <AppSync />
      <NotificationToasts />
      <CommandPalette />
      <Suspense fallback={<div className="route-loading">加载中…</div>}>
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
              <Navigate to="/entities" replace />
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
          path="/linkage"
          element={
            <RequireAuth>
              <Linkage />
            </RequireAuth>
          }
        />
        <Route
          path="/automations"
          element={
            <RequireAuth>
              <Navigate to="/linkage?tab=automations" replace />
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
              <Navigate to="/linkage?tab=scenes" replace />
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
        <Route
          path="/vacuum"
          element={
            <RequireAuth>
              <Vacuum />
            </RequireAuth>
          }
        />
        <Route path="*" element={<Navigate to="/view3d" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}


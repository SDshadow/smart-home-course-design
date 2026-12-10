import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Blinds,
  Compass,
  Droplets,
  Lightbulb,
  Loader2,
  Plug,
  Power,
  Radio,
  Thermometer,
  Tv,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import DeviceQuickMenu from '../components/view3d/DeviceQuickMenu';
import Scene25D from '../components/view3d/Scene25D';
import { catalogApi, deviceApi, floorplanApi } from '../api/endpoints';
import { useDeviceStore } from '../store/useDeviceStore';

const VIEWS = [
  { id: 'north', label: '北', hint: '从北向南' },
  { id: 'east', label: '东', hint: '从东向西' },
  { id: 'south', label: '南', hint: '从南向北' },
  { id: 'west', label: '西', hint: '从西向东' },
];

const DEVICE_ICONS = {
  light: Lightbulb,
  ac: Thermometer,
  curtain: Blinds,
  tv: Tv,
  socket: Plug,
  dehumidifier: Droplets,
  humidifier: Droplets,
  sensor: Radio,
};

function deviceSummary(device) {
  const state = device.state || {};
  if (device.typeKey === 'curtain') {
    const opening = Number(state.opening) || 0;
    if (opening >= 100) return '已打开';
    if (opening <= 0) return '已关闭';
    return `开合 ${opening}%`;
  }
  if (device.typeKey === 'sensor') {
    if (state.occupancy !== undefined) {
      return state.occupancy ? `有人 · ${state.temperature ?? '--'}°C` : '无人';
    }
    return `${state.temperature ?? '--'}°C · ${state.humidity ?? '--'}%`;
  }
  if (device.typeKey === 'ac') {
    return state.power ? `${state.target_temp ?? '--'}°C · ${state.fan_speed || ''}` : '关';
  }
  if (device.typeKey === 'light') {
    return state.power ? `开 · ${state.brightness ?? '--'}%` : '关';
  }
  return state.power ? '开' : '关';
}

function DeviceRow({ device, active, busy, onSelect, onToggle }) {
  const Icon = DEVICE_ICONS[device.typeKey] || Power;
  const canPower = device.capabilities?.power?.writable;
  const online = device.online !== false;

  return (
    <button
      type="button"
      className={`view3d-device ${active ? 'active' : ''} ${online ? '' : 'offline'}`}
      onClick={(event) => onSelect(device.objectId, { x: event.clientX, y: event.clientY })}
      data-testid={`view3d-device-${device.id}`}
    >
      <span className={`view3d-device-icon ${device.state?.power ? 'on' : ''}`}>
        <Icon size={16} />
      </span>
      <span className="view3d-device-copy">
        <strong>{device.name}</strong>
        <small>
          {device.typeName || device.typeKey} · {device.roomName || '未分配'}
        </small>
        <em>{deviceSummary(device)}</em>
      </span>
      {canPower && (
        <span
          role="switch"
          aria-checked={Boolean(device.state?.power)}
          aria-label={`${device.name} 开关`}
          className={`switch compact ${device.state?.power ? 'on' : ''}`}
          data-testid={`view3d-toggle-${device.id}`}
          onClick={(event) => {
            event.stopPropagation();
            onToggle(device);
          }}
        >
          <span className="switch-knob" />
        </span>
      )}
      {busy && <Loader2 size={14} className="spin" />}
    </button>
  );
}

export default function View3D() {
  const [view, setView] = useState('south');
  const [objects, setObjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState(null);
  const [selectedRoom, setSelectedRoom] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [roomOverlay, setRoomOverlay] = useState(null);
  const [roomOverlayVisible, setRoomOverlayVisible] = useState(false);
  const [anchor, setAnchor] = useState({ x: 24, y: 120 });
  const [busyId, setBusyId] = useState(null);
  const overlayTimer = useRef(null);

  const devicesById = useDeviceStore((state) => state.byId);
  const applyState = useDeviceStore((state) => state.applyState);

  const devices = useMemo(
    () =>
      Object.values(devicesById).sort((a, b) => {
        const room = (a.roomName || '').localeCompare(b.roomName || '', 'zh-CN');
        return room || (a.name || '').localeCompare(b.name || '', 'zh-CN');
      }),
    [devicesById],
  );

  const roomNames = useMemo(
    () => Object.fromEntries(rooms.map((room) => [room.id, room.name])),
    [rooms],
  );

  const visibleDevices = useMemo(() => {
    if (!selectedRoom) return devices;
    return devices.filter(
      (device) =>
        String(device.roomId) === String(selectedRoom.id) ||
        device.roomName === selectedRoom.name,
    );
  }, [devices, selectedRoom]);

  const grouped = useMemo(() => {
    const map = new Map();
    for (const device of visibleDevices) {
      const key = device.roomName || '未分配';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(device);
    }
    return [...map.entries()];
  }, [visibleDevices]);

  const selected = devices.find((device) => device.objectId === selectedId) || null;

  useEffect(() => {
    let alive = true;
    floorplanApi
      .get()
      .then((data) => {
        if (alive) setObjects(data.data?.objects || []);
      })
      .catch((err) => {
        if (alive) setError(err.detail || '户型加载失败');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    useDeviceStore.getState().fetchAll();
    catalogApi
      .rooms()
      .then((data) => {
        if (alive) setRooms(Array.isArray(data) ? data : data?.items || []);
      })
      .catch(() => {});
    return () => {
      alive = false;
      document.body.style.cursor = '';
    };
  }, []);

  const togglePower = async (device) => {
    if (!device.capabilities?.power?.writable) return;
    const next = !device.state?.power;
    setBusyId(device.id);
    setError('');
    try {
      const result = await deviceApi.command(device.id, 'power', next);
      if (result.state) applyState(device.id, result.state);
    } catch (err) {
      setError(err.detail || '设备控制失败');
    } finally {
      setBusyId(null);
    }
  };

  const selectDevice = (objectId, point) => {
    if (!objectId) {
      setSelectedId(null);
      return;
    }
    setSelectedId(objectId);
    if (point) setAnchor(point);
  };

  const selectRoom = (room) => {
    if (!room) return;
    setSelectedId(null);
    setSelectedRoom((current) => (current?.id === room.id ? null : room));
  };

  const clearRoom = () => {
    setSelectedRoom(null);
  };

  const handleRoomOverlay = useCallback((overlay) => {
    if (overlay) {
      window.clearTimeout(overlayTimer.current);
      setRoomOverlay(overlay);
      setRoomOverlayVisible(true);
      return;
    }
    setRoomOverlayVisible(false);
    window.clearTimeout(overlayTimer.current);
    overlayTimer.current = window.setTimeout(() => setRoomOverlay(null), 180);
  }, []);

  useEffect(
    () => () => {
      window.clearTimeout(overlayTimer.current);
    },
    [],
  );

  return (
    <div className="app-page view3d-page" data-testid="view3d-page">
      <AppNav />
      <main className="page-body view3d-body">
        <div className="page-heading view3d-heading">
          <div>
            <h2>3D 全景</h2>
            <p>固定东南西北视角，立体俯视整个家；灯光以房间明暗呈现，悬停查看房间、点击筛选设备，布局只读。</p>
          </div>
          <div className="view3d-views" role="group" aria-label="选择视角">
            <Compass size={16} />
            {VIEWS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`view3d-view-btn ${view === item.id ? 'active' : ''}`}
                onClick={() => setView(item.id)}
                aria-pressed={view === item.id}
                title={item.hint}
                data-testid={`view3d-view-${item.id}`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="view3d-shell">
          <section className="view3d-canvas-wrap" data-testid="view3d-canvas">
            {objects.length > 0 ? (
              <Scene25D
                objects={objects}
                view={view}
                selectedId={selectedId}
                onSelect={selectDevice}
                roomNames={roomNames}
                onRoomSelect={selectRoom}
                onRoomOverlay={handleRoomOverlay}
              />
            ) : (
              <div className="view3d-empty">
                {loading ? <Loader2 size={22} className="spin" /> : '暂无户型数据'}
              </div>
            )}

            {roomOverlay && (
              <div
                className={`view3d-frost-wrap ${roomOverlayVisible ? 'visible' : ''}`}
                aria-hidden="true"
              >
                <div
                  className="view3d-frost"
                  style={{
                    clipPath: `path('${roomOverlay.polygons
                      .map((polygon) => {
                        const points = polygon
                          .map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`)
                          .join(' L ');
                        return `M ${points} Z`;
                      })
                      .join(' ')}')`,
                  }}
                />
              </div>
            )}

            {loading && objects.length > 0 && (
              <div className="view3d-loading">
                <Loader2 size={16} className="spin" /> 加载中…
              </div>
            )}

            <div className="view3d-compass">
              <span>俯视</span>
              <strong>{VIEWS.find((item) => item.id === view)?.label}</strong>
              <small>{VIEWS.find((item) => item.id === view)?.hint}</small>
            </div>

            {selected && (
              <DeviceQuickMenu
                device={selected}
                anchor={anchor}
                summary={deviceSummary(selected)}
                busy={busyId === selected.id}
                onClose={() => setSelectedId(null)}
                onTogglePower={togglePower}
              />
            )}
          </section>

          <aside className="view3d-sidebar panel">
            <header>
              <div>
                <h3 data-testid="view3d-room-title">
                  {selectedRoom ? selectedRoom.name : '设备'}
                </h3>
                <p>
                  {selectedRoom
                    ? `${visibleDevices.length} 台设备 · 点击“全部”返回`
                    : `${devices.length} 台设备 · 点击房间查看`}
                </p>
              </div>
              {selectedRoom && (
                <button
                  type="button"
                  className="view3d-room-clear"
                  onClick={clearRoom}
                  data-testid="view3d-room-clear"
                >
                  全部
                </button>
              )}
            </header>
            <div className="view3d-device-list">
              {grouped.map(([room, items]) => (
                <section key={room} className="view3d-room">
                  <h4>
                    {room}
                    <span>{items.length}</span>
                  </h4>
                  {items.map((device) => (
                    <DeviceRow
                      key={device.id}
                      device={device}
                      active={device.objectId === selectedId}
                      busy={busyId === device.id}
                      onSelect={selectDevice}
                      onToggle={togglePower}
                    />
                  ))}
                </section>
              ))}
              {visibleDevices.length === 0 && (
                <p className="muted">
                  {selectedRoom ? '该房间暂无设备' : '暂无设备'}
                </p>
              )}
            </div>
          </aside>
        </div>
      </main>
    </div>
  );
}




import React, { useEffect, useMemo, useState } from 'react';
import {
  Blinds,
  Bot,
  Calendar,
  Clock,
  Cloud,
  CloudRain,
  CloudSun,
  Droplets,
  Home,
  Lightbulb,
  Loader2,
  Pause,
  Play,
  Plug,
  Power,
  Radio,
  Sun,
  Thermometer,
  Tv,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import DeviceQuickMenu from '../components/view3d/DeviceQuickMenu';
import Scene25D from '../components/view3d/Scene25D';
import { floorplanBounds } from '../utils/floorplanBounds';
import { catalogApi, deviceApi, floorplanApi } from '../api/endpoints';
import { useDeviceStore } from '../store/useDeviceStore';
import { weatherCondition } from '../utils/weather';

const DEVICE_ICONS = {
  light: Lightbulb,
  ac: Thermometer,
  curtain: Blinds,
  tv: Tv,
  socket: Plug,
  dehumidifier: Droplets,
  humidifier: Droplets,
  sensor: Radio,
  vacuum: Bot,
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
  if (device.typeKey === 'vacuum') {
    const status = state.status || 'idle';
    const labels = {
      idle: '待机',
      cleaning: '清扫中',
      paused: '已暂停',
      returning: '回充中',
      docked: '已回到起始位',
      error: '故障',
    };
    const label = state.statusLabel || labels[status] || status;
    return `电量 ${state.battery ?? '--'}% · ${label}`;
  }
  return state.power ? '开' : '关';
}

function DeviceRow({ device, active, busy, onSelect, onToggle, onVacuum }) {
  const Icon = DEVICE_ICONS[device.typeKey] || Power;
  const canPower = device.capabilities?.power?.writable;
  const online = device.online !== false;
  const isVacuum = device.typeKey === 'vacuum';
  const vacuumStatus = device.state?.status || 'idle';
  const vacuumActive = vacuumStatus === 'cleaning' || vacuumStatus === 'returning';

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
      {isVacuum && (
        <span className="view3d-vacuum-actions">
          <span
            role="button"
            tabIndex={0}
            className="icon-btn"
            aria-label={vacuumActive ? '暂停清扫' : vacuumStatus === 'paused' ? '继续清扫' : '开始清扫'}
            data-testid={`view3d-vacuum-toggle-${device.id}`}
            onClick={(event) => {
              event.stopPropagation();
              if (busy) return;
              onVacuum(device, vacuumActive ? 'pause' : vacuumStatus === 'paused' ? 'resume' : 'start');
            }}
          >
            {vacuumActive ? <Pause size={14} /> : <Play size={14} />}
          </span>
          {vacuumStatus !== 'idle' && vacuumStatus !== 'docked' && vacuumStatus !== 'returning' && (
            <span
              role="button"
              tabIndex={0}
              className="icon-btn"
              aria-label="回充"
              data-testid={`view3d-vacuum-dock-${device.id}`}
              onClick={(event) => {
                event.stopPropagation();
                if (busy) return;
                onVacuum(device, 'dock');
              }}
            >
              <Home size={14} />
            </span>
          )}
        </span>
      )}
      {busy && <Loader2 size={14} className="spin" />}
    </button>
  );
}

export default function View3D() {
  const [objects, setObjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState(null);
  const [selectedRoom, setSelectedRoom] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [anchor, setAnchor] = useState({ x: 24, y: 120 });
  const [busyId, setBusyId] = useState(null);

  const devicesById = useDeviceStore((state) => state.byId);
  const applyState = useDeviceStore((state) => state.applyState);
  const envByRoom = useDeviceStore((state) => state.envByRoom);
  const outdoorTemp = useDeviceStore((state) => state.outdoorTemp);
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const envRooms = useMemo(() => Object.values(envByRoom || {}), [envByRoom]);
  const livingEnv =
    envRooms.find((room) => room.roomName === '客厅' || room.roomId === 1) ||
    envRooms[0] ||
    null;
  const humidityValue = Number(livingEnv?.humidity);
  const humidity = Number.isFinite(humidityValue) ? `${Math.round(humidityValue)}%` : '--';
  const indoorTempValue = Number(livingEnv?.temperature);
  const weather = weatherCondition({
    outdoorTemp,
    humidity: livingEnv?.humidity,
    illuminance: livingEnv?.illuminance,
  });
  const WeatherIcon = weather.includes('雨')
    ? CloudRain
    : weather === '多云'
      ? CloudSun
      : weather === '阴'
        ? Cloud
        : Sun;
  const hour = now.getHours();
  const greeting =
    hour < 6 ? '夜深了' : hour < 11 ? '早上好' : hour < 13 ? '中午好' : hour < 18 ? '下午好' : '晚上好';
  const dateText = now.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });
  const weekday = now.toLocaleDateString('zh-CN', { weekday: 'long' });
  const timeText = now.toLocaleTimeString('zh-CN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
  const outdoorText = Number.isFinite(Number(outdoorTemp))
    ? `室外 ${Math.round(Number(outdoorTemp))}°C`
    : '室外 --°C';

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

  const homeAspect = useMemo(() => {
    if (!objects.length) return 0.82;
    const bounds = floorplanBounds(objects);
    const ratio = bounds.w / Math.max(1, bounds.d);
    return Math.min(1.15, Math.max(0.55, ratio));
  }, [objects]);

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

  const vacuumAction = async (device, action) => {
    if (device.typeKey !== 'vacuum') return;
    setBusyId(device.id);
    setError('');
    try {
      const result = await deviceApi.command(device.id, 'action', action);
      if (result.state) applyState(device.id, result.state);
    } catch (err) {
      setError(err.detail || '扫地机器人控制失败');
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

  return (
    <div className="app-page view3d-page" data-testid="view3d-page">
      <AppNav />
      <main className="page-body view3d-body">
        <div className="view3d-hero">
          <div className="view3d-hero-copy">
            <span className="view3d-eyebrow">全景首页 · 3D 全景</span>
            <h2>我的家</h2>
            <p>{greeting}，点击房间或设备即可查看与控制。</p>
          </div>
          <div className="view3d-widgets" data-testid="view3d-widgets">
            <div className="view3d-widget" data-testid="hero-date">
              <span className="view3d-widget-icon">
                <Calendar size={16} />
              </span>
              <div>
                <span>当前日期</span>
                <strong>{dateText}</strong>
                <small>{weekday}</small>
              </div>
            </div>
            <div className="view3d-widget" data-testid="hero-time">
              <span className="view3d-widget-icon">
                <Clock size={16} />
              </span>
              <div>
                <span>当前时间</span>
                <strong>{timeText}</strong>
                <small>{greeting}</small>
              </div>
            </div>
            <div className="view3d-widget" data-testid="hero-weather">
              <span className="view3d-widget-icon">
                <WeatherIcon size={16} />
              </span>
              <div>
                <span>天气状态</span>
                <strong>{weather}</strong>
                <small>{outdoorText}</small>
              </div>
            </div>
            <div className="view3d-widget" data-testid="hero-humidity">
              <span className="view3d-widget-icon">
                <Droplets size={16} />
              </span>
              <div>
                <span>湿度</span>
                <strong>{humidity}</strong>
                <small>
                  {Number.isFinite(indoorTempValue)
                    ? `室温 ${Math.round(indoorTempValue)}°C`
                    : livingEnv?.roomName || '室内湿度'}
                </small>
              </div>
            </div>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="view3d-shell" style={{ '--home-aspect': homeAspect }}>
          <section className="view3d-canvas-wrap" data-testid="view3d-canvas">
            {objects.length > 0 ? (
              <Scene25D
                objects={objects}
                selectedId={selectedId}
                onSelect={selectDevice}
                roomNames={roomNames}
                onRoomSelect={selectRoom}
              />
            ) : (
              <div className="view3d-empty">
                {loading ? <Loader2 size={22} className="spin" /> : '暂无户型数据'}
              </div>
            )}

            {loading && objects.length > 0 && (
              <div className="view3d-loading">
                <Loader2 size={16} className="spin" /> 加载中…
              </div>
            )}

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
                      onVacuum={vacuumAction}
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



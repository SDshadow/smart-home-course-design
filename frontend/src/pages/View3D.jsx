import React, { useEffect, useMemo, useState } from 'react';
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
  X,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import CapabilityControl from '../components/devices/CapabilityControl';
import Scene25D from '../components/view3d/Scene25D';
import { deviceApi, floorplanApi } from '../api/endpoints';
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

const STATE_LABELS = {
  power: '开关',
  brightness: '亮度',
  color_temp: '色温',
  opening: '开合度',
  target_temp: '目标温度',
  fan_speed: '风速',
  mode: '模式',
  target_humidity: '目标湿度',
  current_humidity: '当前湿度',
  current_temp: '当前温度',
  humidity: '湿度',
  temperature: '温度',
  occupancy: '人体存在',
  illuminance: '光照',
  volume: '音量',
  input: '信号源',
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
      onClick={() => onSelect(device.objectId)}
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
  const [busyId, setBusyId] = useState(null);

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

  const grouped = useMemo(() => {
    const map = new Map();
    for (const device of devices) {
      const key = device.roomName || '未分配';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(device);
    }
    return [...map.entries()];
  }, [devices]);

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

  const selectedCaps = selected
    ? Object.entries(selected.capabilities || {}).filter(([, schema]) => schema.writable)
    : [];
  const selectedState = selected
    ? Object.entries(selected.state || {}).filter(
        ([key, value]) => key !== 'status' && value !== null && value !== undefined,
      )
    : [];

  return (
    <div className="app-page view3d-page" data-testid="view3d-page">
      <AppNav />
      <main className="page-body view3d-body">
        <div className="page-heading view3d-heading">
          <div>
            <h2>3D 全景</h2>
            <p>固定东南西北视角，俯视整个家；仅用于查看状态和控制设备，布局只读。</p>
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
                onSelect={setSelectedId}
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

            <div className="view3d-compass">
              <span>俯视</span>
              <strong>{VIEWS.find((item) => item.id === view)?.label}</strong>
              <small>{VIEWS.find((item) => item.id === view)?.hint}</small>
            </div>

            {selected && (
              <aside className="view3d-panel" data-testid="view3d-panel">
                <header>
                  <div>
                    <h3>{selected.name}</h3>
                    <p>
                      {selected.typeName || selected.typeKey} ·{' '}
                      {selected.roomName || '未分配'} ·{' '}
                      {selected.online === false ? '离线' : '在线'}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => setSelectedId(null)}
                    data-testid="view3d-panel-close"
                    aria-label="关闭设备面板"
                  >
                    <X size={16} />
                  </button>
                </header>

                <div className="view3d-panel-state">
                  <span className="view3d-state-dot" />
                  当前状态：{deviceSummary(selected)}
                </div>

                {selected.capabilities?.power?.writable && (
                  <button
                    type="button"
                    className={`btn-primary view3d-power ${selected.state?.power ? 'on' : ''}`}
                    onClick={() => togglePower(selected)}
                    disabled={busyId === selected.id}
                    data-testid="view3d-power"
                  >
                    <Power size={15} />
                    {busyId === selected.id
                      ? '执行中…'
                      : selected.state?.power
                        ? '关闭设备'
                        : '打开设备'}
                  </button>
                )}

                {selectedCaps.length > 0 ? (
                  <div className="view3d-controls">
                    {selectedCaps.map(([capability, schema]) => (
                      <CapabilityControl
                        key={capability}
                        device={selected}
                        capability={capability}
                        schema={schema}
                      />
                    ))}
                  </div>
                ) : (
                  <dl className="view3d-readonly">
                    {selectedState.map(([key, value]) => (
                      <div key={key}>
                        <dt>{STATE_LABELS[key] || key}</dt>
                        <dd>{String(value)}</dd>
                      </div>
                    ))}
                  </dl>
                )}

                <p className="view3d-panel-hint">
                  此页面不提供家具拖拽或户型编辑；布局请在「户型编辑」中修改。
                </p>
              </aside>
            )}
          </section>

          <aside className="view3d-sidebar panel">
            <header>
              <div>
                <h3>设备</h3>
                <p>{devices.length} 台设备 · 点击行查看状态</p>
              </div>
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
                      onSelect={setSelectedId}
                      onToggle={togglePower}
                    />
                  ))}
                </section>
              ))}
              {devices.length === 0 && <p className="muted">暂无设备</p>}
            </div>
          </aside>
        </div>
      </main>
    </div>
  );
}

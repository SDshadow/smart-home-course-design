import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ChevronDown, History, Radio, Search } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import CapabilityControl from '../components/devices/CapabilityControl';
import NLBar from '../components/devices/NLBar';
import Sparkline from '../components/devices/Sparkline';
import { deviceApi } from '../api/endpoints';
import { formatTime } from '../api/client';
import { DOMAIN_LABELS, formatEntityState } from '../constants/labels';
import { useCatalogStore } from '../store/useCatalogStore';
import { useDeviceStore } from '../store/useDeviceStore';

const STATE_LABELS = {
  power: '开关',
  status: '状态',
  current_temp: '当前温度',
  indoor_humidity: '室内湿度',
  current_humidity: '当前湿度',
  power_w: '功率',
};

function historyCapability(device) {
  if (device.typeKey === 'ac') return 'current_temp';
  if (device.typeKey === 'dehumidifier') return 'current_humidity';
  if (device.typeKey === 'light') return 'brightness';
  if (device.typeKey === 'curtain') return 'opening';
  return null;
}

function DeviceCard({ device }) {
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const capabilities = device.capabilities || {};
  const writable = Object.entries(capabilities).filter(([, schema]) => schema.writable);
  const readonly = Object.entries(capabilities).filter(
    ([key, schema]) => !schema.writable && key !== 'status' && schema.type !== 'string',
  );
  const cap = historyCapability(device);

  const loadHistory = async () => {
    if (!cap || showHistory) {
      setShowHistory(!showHistory);
      return;
    }
    setLoadingHistory(true);
    try {
      const rows = await deviceApi.history(device.id, cap, 80);
      setHistory(rows.map((row) => row.value));
      setShowHistory(true);
    } finally {
      setLoadingHistory(false);
    }
  };

  return (
    <article className={`device-card ${device.online ? '' : 'offline'}`}>
      <header>
        <div>
          <h3>{device.name}</h3>
          <p>
            {device.typeName} · {device.roomName || '未分配房间'}
          </p>
        </div>
        <span className={`online-dot ${device.online ? 'on' : 'off'}`}>
          {device.online ? '在线' : '离线'}
        </span>
      </header>

      {device.entities?.length > 0 && (
        <div className="device-entities">
          {device.entities.map((entity) => (
            <Link
              key={entity.entityId}
              to={`/entities/${encodeURIComponent(entity.entityId)}`}
              className="entity-chip"
              title={entity.entityId}
            >
              {DOMAIN_LABELS[entity.domain] || entity.domain} · {formatEntityState(entity.domain, entity.state, entity.unit)}
            </Link>
          ))}
        </div>
      )}

      <div className="readonly-grid">
        {readonly.map(([key, schema]) => (
          <div key={key}>
            <span>{schema.label || STATE_LABELS[key] || key}</span>
            <strong>
              {typeof device.state?.[key] === 'boolean'
                ? device.state[key]
                  ? '开'
                  : '关'
                : String(device.state?.[key] ?? '--')}
              <em>{schema.unit || ''}</em>
            </strong>
          </div>
        ))}
        <div>
          <span>最近上报</span>
          <strong className="small">{formatTime(device.reportedAt)}</strong>
        </div>
      </div>

      <div className="cap-list">
        {writable.map(([key, schema]) => (
          <CapabilityControl key={key} device={device} capability={key} schema={schema} />
        ))}
      </div>

      {cap && (
        <div className="device-history">
          <button className="link-button" onClick={loadHistory}>
            <History size={13} /> {showHistory ? '收起历史' : '查看历史曲线'}
            <ChevronDown size={13} className={showHistory ? 'rotated' : ''} />
          </button>
          {showHistory && (
            <div className="history-body">
              {loadingHistory ? (
                <div className="muted">加载中…</div>
              ) : (
                <Sparkline
                  points={history}
                  unit={device.capabilities?.[cap]?.unit || ''}
                  color={device.typeKey === 'light' ? '#fbbf24' : '#a78bfa'}
                />
              )}
            </div>
          )}
        </div>
      )}
    </article>
  );
}

export default function Devices() {
  const byId = useDeviceStore((state) => state.byId);
  const connected = useDeviceStore((state) => state.connected);
  const fetchAll = useDeviceStore((state) => state.fetchAll);
  const rooms = useCatalogStore((state) => state.rooms);
  const loadCatalog = useCatalogStore((state) => state.load);
  const [query, setQuery] = useState('');
  const [roomFilter, setRoomFilter] = useState('all');

  useEffect(() => {
    fetchAll();
    loadCatalog();
  }, [fetchAll, loadCatalog]);

  const devices = useMemo(() => {
    let list = Object.values(byId);
    if (roomFilter !== 'all') {
      list = list.filter((device) => String(device.roomId) === String(roomFilter));
    }
    if (query.trim()) {
      const needle = query.trim().toLowerCase();
      list = list.filter(
        (device) =>
          device.name.toLowerCase().includes(needle) ||
          (device.typeName || '').toLowerCase().includes(needle),
      );
    }
    return list.sort((a, b) => (a.roomId || 0) - (b.roomId || 0) || a.id - b.id);
  }, [byId, query, roomFilter]);

  const grouped = useMemo(() => {
    const map = new Map();
    for (const device of devices) {
      const key = device.roomName || '未分配房间';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(device);
    }
    return [...map.entries()];
  }, [devices]);

  const onlineCount = devices.filter((device) => device.online).length;

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>设备中心</h2>
            <p>统一查看状态、下发控制命令，并观察命令执行反馈。</p>
          </div>
          <div className={`live-banner ${connected ? 'on' : 'off'}`}>
            <Radio size={15} />
            {connected ? 'WebSocket 实时同步中' : '实时连接断开，正在重连'}
          </div>
        </div>

        <div className="stat-row">
          <div className="stat-card">
            <Activity size={18} />
            <div>
              <strong>{devices.length}</strong>
              <span>设备总数</span>
            </div>
          </div>
          <div className="stat-card">
            <span className="status-led on" />
            <div>
              <strong>{onlineCount}</strong>
              <span>在线设备</span>
            </div>
          </div>
          <div className="stat-card">
            <span className="status-led off" />
            <div>
              <strong>{devices.length - onlineCount}</strong>
              <span>离线设备</span>
            </div>
          </div>
        </div>

        <div className="toolbar">
          <label className="search-box">
            <Search size={15} />
            <input
              placeholder="搜索设备名称或类型"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <select value={roomFilter} onChange={(event) => setRoomFilter(event.target.value)}>
            <option value="all">全部房间</option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.name}
              </option>
            ))}
          </select>
        </div>

        <NLBar />

        {grouped.length === 0 && <div className="empty-state">没有匹配的设备</div>}

        {grouped.map(([roomName, list]) => (
          <section key={roomName} className="room-section">
            <h3 className="room-title">
              {roomName}
              <span>{list.length} 个设备</span>
            </h3>
            <div className="device-grid">
              {list.map((device) => (
                <DeviceCard key={device.id} device={device} />
              ))}
            </div>
          </section>
        ))}
      </main>
    </div>
  );
}

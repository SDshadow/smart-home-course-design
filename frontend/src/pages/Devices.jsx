import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, ChevronDown, Download, History, Radio, Search, Upload } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import CapabilityControl from '../components/devices/CapabilityControl';
import NLBar from '../components/devices/NLBar';
import Sparkline from '../components/devices/Sparkline';
import { catalogApi, deviceApi } from '../api/endpoints';
import { downloadBlob, formatTime } from '../api/client';
import { useCatalogStore } from '../store/useCatalogStore';
import { useDesignStore } from '../store/useDesignStore';
import { useDeviceStore } from '../store/useDeviceStore';
import { useFloorplanStore } from '../store/useFloorplanStore';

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

function errorText(error, fallback) {
  const detail = error?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail)) {
    const text = detail.map((item) => item?.msg).filter(Boolean).join('；');
    if (text) return text;
  }
  return error?.message || fallback;
}

export default function Devices() {
  const byId = useDeviceStore((state) => state.byId);
  const connected = useDeviceStore((state) => state.connected);
  const fetchAll = useDeviceStore((state) => state.fetchAll);
  const applyDevices = useDeviceStore((state) => state.applyDevices);
  const rooms = useCatalogStore((state) => state.rooms);
  const types = useCatalogStore((state) => state.types);
  const loadCatalog = useCatalogStore((state) => state.load);
  const [query, setQuery] = useState('');
  const [roomFilter, setRoomFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [categoryObjectIds, setCategoryObjectIds] = useState(null);
  const [notice, setNotice] = useState(null);
  const [exporting, setExporting] = useState('');
  const [importing, setImporting] = useState(false);
  const fileInputRef = useRef(null);

  useEffect(() => {
    fetchAll();
    loadCatalog();
  }, [fetchAll, loadCatalog]);

  const categories = useMemo(
    () => [...new Set(types.map((type) => type.category).filter(Boolean))].sort(),
    [types],
  );

  const categoryTypeKeys = useMemo(
    () => new Set(types.filter((type) => type.category === categoryFilter).map((type) => type.key)),
    [types, categoryFilter],
  );

  useEffect(() => {
    if (categoryFilter === 'all') {
      setCategoryObjectIds(null);
      return undefined;
    }
    let cancelled = false;
    setCategoryObjectIds(null);
    // 类别筛选交给后端：GET /api/furniture?category=，同时带上当前房间。
    catalogApi
      .furniture({
        category: categoryFilter,
        roomId: roomFilter === 'all' ? undefined : roomFilter,
      })
      .then((result) => {
        if (cancelled) return;
        setCategoryObjectIds(
          new Set((result.items || []).map((item) => item.objectId).filter(Boolean)),
        );
      })
      .catch(() => {
        if (!cancelled) setCategoryObjectIds(null);
      });
    return () => {
      cancelled = true;
    };
  }, [categoryFilter, roomFilter]);

  const devices = useMemo(() => {
    let list = Object.values(byId);
    if (roomFilter !== 'all') {
      list = list.filter((device) => String(device.roomId) === String(roomFilter));
    }
    if (categoryFilter !== 'all') {
      list = list.filter((device) => {
        if (categoryObjectIds) {
          return (
            categoryObjectIds.has(device.objectId) ||
            (!device.objectId && categoryTypeKeys.has(device.typeKey))
          );
        }
        return categoryTypeKeys.has(device.typeKey) || device.category === categoryFilter;
      });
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
  }, [byId, query, roomFilter, categoryFilter, categoryObjectIds, categoryTypeKeys]);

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

  const handleExportJson = async () => {
    setExporting('json');
    setNotice(null);
    try {
      const data = await catalogApi.exportItems('json');
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: 'application/json;charset=utf-8',
      });
      downloadBlob(blob, 'furniture.json');
      setNotice({
        kind: 'success',
        text: `已导出 ${data.items?.length ?? 0} 件家具（JSON）`,
      });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, '导出 JSON 失败') });
    } finally {
      setExporting('');
    }
  };

  const handleExportCsv = async () => {
    setExporting('csv');
    setNotice(null);
    try {
      await catalogApi.exportItems('csv');
      setNotice({ kind: 'success', text: 'CSV 文件已开始下载' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, '导出 CSV 失败') });
    } finally {
      setExporting('');
    }
  };

  const handleImportFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setImporting(true);
    setNotice(null);
    try {
      const text = await file.text();
      let parsed;
      try {
        parsed = JSON.parse(text);
      } catch {
        throw new Error('JSON 解析失败，请检查文件内容');
      }
      const items = Array.isArray(parsed) ? parsed : parsed?.items;
      if (!Array.isArray(items) || items.length === 0) {
        throw new Error('文件中没有可导入的家具数据');
      }
      const result = await catalogApi.importItems(items, 'merge');
      const importedCount = result.imported ?? items.length;
      try {
        if (result.data?.objects) useDesignStore.getState().setObjects(result.data.objects);
        if (result.revision !== undefined && result.revision !== null) {
          useFloorplanStore.getState().setRevision(result.revision);
        }
        if (Array.isArray(result.devices)) applyDevices(result.devices);
        await fetchAll();
      } catch {
        /* 导入已成功，前端刷新失败不覆盖成功提示 */
      }
      if (categoryFilter !== 'all') setCategoryFilter('all');
      setNotice({
        kind: 'success',
        text: `已导入 ${importedCount} 件，刷新页面查看`,
      });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, '导入失败') });
    } finally {
      setImporting(false);
    }
  };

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

        <div className="toolbar" style={{ flexWrap: 'wrap' }}>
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
          <select
            value={categoryFilter}
            onChange={(event) => setCategoryFilter(event.target.value)}
          >
            <option value="all">全部类别</option>
            {categories.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn-ghost"
            onClick={handleExportJson}
            disabled={exporting === 'json'}
          >
            <Download size={14} /> {exporting === 'json' ? '导出中…' : '导出 JSON'}
          </button>
          <button
            type="button"
            className="btn-ghost"
            onClick={handleExportCsv}
            disabled={exporting === 'csv'}
          >
            <Download size={14} /> {exporting === 'csv' ? '导出中…' : '导出 CSV'}
          </button>
          <button
            type="button"
            className="btn-ghost"
            onClick={() => fileInputRef.current?.click()}
            disabled={importing}
          >
            <Upload size={14} /> {importing ? '导入中…' : '导入'}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            style={{ display: 'none' }}
            onChange={handleImportFile}
          />
        </div>

        {notice && (
          <div className={`alert ${notice.kind}`} style={{ marginTop: 12 }}>
            {notice.text}
          </div>
        )}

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

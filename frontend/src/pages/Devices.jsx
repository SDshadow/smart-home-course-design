import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ChevronDown, Download, History, Radio, Search, Upload } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import CapabilityControl from '../components/devices/CapabilityControl';
import NLBar from '../components/devices/NLBar';
import Sparkline from '../components/devices/Sparkline';
import MoreInfoDialog from '../components/ha/MoreInfoDialog';
import ServiceCallDialog from '../components/ha/ServiceCallDialog';
import { catalogApi, deviceApi } from '../api/endpoints';
import { formatTime } from '../api/client';
import { DOMAIN_LABELS, formatEntityState } from '../constants/labels';
import { useAuthStore } from '../store/useAuthStore';
import { useCatalogStore } from '../store/useCatalogStore';
import { useDeviceStore } from '../store/useDeviceStore';
import { can } from '../utils/permissions';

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

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  // 立即回收会导致部分浏览器下载被取消，延迟释放更稳妥。
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function DeviceCard({ device, onOpenEntity }) {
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
          <h3>
            <Link
              to={`/devices/${device.id}`}
              className="device-card-title-link"
              data-testid={`device-detail-link-${device.id}`}
            >
              {device.name}
            </Link>
          </h3>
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
            <button
              key={entity.entityId}
              type="button"
              className="entity-chip entity-chip-button"
              title={`${entity.entityId} · 点击查看状态与历史`}
              data-testid={`device-entity-${entity.entityId}`}
              onClick={() => onOpenEntity(entity)}
            >
              {DOMAIN_LABELS[entity.domain] || entity.domain} · {formatEntityState(entity.domain, entity.state, entity.unit)}
            </button>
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
                  color={device.typeKey === 'light' ? '#f5f5f5' : '#a3a3a3'}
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
  const applyDevices = useDeviceStore((state) => state.applyDevices);
  const rooms = useCatalogStore((state) => state.rooms);
  const loadCatalog = useCatalogStore((state) => state.load);
  const user = useAuthStore((state) => state.user);
  const canEdit = can(user, 'edit');
  const [query, setQuery] = useState('');
  const [roomFilter, setRoomFilter] = useState('all');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [importing, setImporting] = useState(false);
  const [moreInfo, setMoreInfo] = useState(null);
  const [serviceEntity, setServiceEntity] = useState(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    fetchAll();
    loadCatalog();
  }, [fetchAll, loadCatalog]);

  const exportFurniture = async (format) => {
    try {
      const blob = await catalogApi.exportItems(format);
      downloadBlob(blob, `furniture-export.${format}`);
      setMessage(`已导出 ${format.toUpperCase()} 文件`);
      setError('');
    } catch (err) {
      setMessage('');
      setError(err.detail || '导出失败');
    }
  };

  const importFurniture = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      setImporting(true);
      const isCsv = file.name.toLowerCase().endsWith('.csv');
      const content = await file.text();
      if (!content.trim()) throw new Error('文件内容为空');

      let items;
      if (!isCsv) {
        let payload;
        try {
          payload = JSON.parse(content);
        } catch {
          throw new Error('JSON 文件格式错误，无法解析');
        }
        items = Array.isArray(payload) ? payload : payload?.items;
        if (!Array.isArray(items) || items.length === 0) {
          throw new Error('JSON 中缺少非空的 items 数组');
        }
      }

      const replace = window.confirm(
        `导入「${file.name}」\n\n「确定」= 覆盖现有家具（replace）\n「取消」= 合并追加（merge）`,
      );
      const mode = replace ? 'replace' : 'merge';

      const result = isCsv
        ? await catalogApi.importCsv(content, mode)
        : await catalogApi.importItems(items, mode);

      if (result.devices) applyDevices(result.devices);
      await fetchAll();
      setMessage(`已导入 ${result.imported} 件（${mode === 'replace' ? '覆盖' : '合并'}模式）`);
      setError('');
    } catch (err) {
      setMessage('');
      setError(err.detail || err.message || '导入失败');
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
      setImporting(false);
    }
  };

  const devices = useMemo(() => {
    let list = Object.values(byId);
    if (roomFilter !== 'all') {
      list = list.filter((device) => String(device.roomId) === String(roomFilter));
    }
    if (query.trim()) {
      const needle = query.trim().toLowerCase();
      list = list.filter((device) => {
        const haystack = [
          device.name,
          device.typeName,
          ...(device.entities || []).map((entity) => `${entity.name || ''} ${entity.entityId || ''}`),
        ]
          .join(' ')
          .toLowerCase();
        return haystack.includes(needle);
      });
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
            <p>统一查看状态、控制设备、查看实体状态与历史，并下发命令。</p>
          </div>
          <div className={`live-banner ${connected ? 'on' : 'off'}`}>
            <Radio size={15} />
            {connected ? 'WebSocket 实时同步中' : '实时连接断开，正在重连'}
          </div>
        </div>

        {message && (
          <div className="alert success" data-testid="furniture-io-message">
            {message}
          </div>
        )}
        {error && (
          <div className="alert error" data-testid="furniture-io-error">
            {error}
          </div>
        )}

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
              placeholder="搜索设备名称、类型、实体或状态"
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
          <button
            className="btn-ghost"
            onClick={() => exportFurniture('json')}
            data-testid="export-furniture-json"
          >
            <Download size={14} /> 导出 JSON
          </button>
          <button
            className="btn-ghost"
            onClick={() => exportFurniture('csv')}
            data-testid="export-furniture-csv"
          >
            <Download size={14} /> 导出 CSV
          </button>
          <button
            className="btn-ghost"
            onClick={() => fileInputRef.current?.click()}
            disabled={!canEdit || importing}
            title={canEdit ? '从 CSV 或 JSON 批量导入家具' : '当前账号没有编辑权限'}
            data-testid="import-furniture"
          >
            <Upload size={14} /> {importing ? '导入中…' : '导入'}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.json"
            hidden
            onChange={importFurniture}
            data-testid="import-furniture-file"
          />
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
                <DeviceCard
                  key={device.id}
                  device={device}
                  onOpenEntity={setMoreInfo}
                />
              ))}
            </div>
          </section>
        ))}

        {moreInfo && (
          <MoreInfoDialog
            entity={moreInfo}
            onClose={() => setMoreInfo(null)}
            onUpdated={() => fetchAll()}
            onService={(detail) => {
              setMoreInfo(null);
              setServiceEntity(detail);
            }}
          />
        )}
        {serviceEntity && (
          <ServiceCallDialog
            entity={serviceEntity}
            onClose={() => setServiceEntity(null)}
            onSuccess={() => fetchAll()}
          />
        )}
      </main>
    </div>
  );
}

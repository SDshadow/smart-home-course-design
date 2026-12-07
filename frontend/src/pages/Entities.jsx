import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Radio, Search, SlidersHorizontal } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import EntityIcon from '../components/entities/EntityIcon';
import { entityApi } from '../api/endpoints';
import { formatTime } from '../api/client';
import { DOMAIN_LABELS, formatEntityState } from '../constants/labels';
import { useCatalogStore } from '../store/useCatalogStore';

const DOMAIN_OPTIONS = ['light', 'climate', 'cover', 'sensor', 'binary_sensor', 'humidifier', 'media_player', 'switch'];

export default function Entities() {
  const [entities, setEntities] = useState([]);
  const [mqtt, setMqtt] = useState(null);
  const [query, setQuery] = useState('');
  const [domain, setDomain] = useState('all');
  const [area, setArea] = useState('all');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const rooms = useCatalogStore((state) => state.rooms);
  const loadCatalog = useCatalogStore((state) => state.load);

  const load = async () => {
    setLoading(true);
    try {
      const [data, status] = await Promise.all([entityApi.list(), entityApi.mqttStatus()]);
      setEntities(data.items);
      setMqtt(status);
      setError('');
    } catch (err) {
      setError(err.detail || '实体加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    loadCatalog();
    const timer = window.setInterval(load, 8000);
    return () => window.clearInterval(timer);
  }, [loadCatalog]);

  const filtered = useMemo(() => {
    let list = entities;
    if (domain !== 'all') list = list.filter((item) => item.domain === domain);
    if (area !== 'all') list = list.filter((item) => String(item.device?.areaId) === String(area));
    if (query.trim()) {
      const needle = query.trim().toLowerCase();
      list = list.filter(
        (item) =>
          item.name.toLowerCase().includes(needle) ||
          item.entityId.toLowerCase().includes(needle) ||
          (item.device?.name || '').toLowerCase().includes(needle),
      );
    }
    return list;
  }, [entities, domain, area, query]);

  const grouped = useMemo(() => {
    const map = new Map();
    for (const entity of filtered) {
      const key = entity.device?.areaName || '未分配区域';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(entity);
    }
    return [...map.entries()];
  }, [filtered]);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>实体</h2>
            <p>按 Home Assistant 的实体模型查看状态、属性与历史，并可通过 MQTT 或页面控制。</p>
          </div>
          <div className={`live-banner ${mqtt?.connected ? 'on' : 'off'}`}>
            <Radio size={15} />
            MQTT {mqtt?.connected ? '已连接' : mqtt?.enabled ? '未连接' : '未启用'}
            {mqtt?.connected && <span className="muted"> · {mqtt.baseTopic}</span>}
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="stat-row">
          <div className="stat-card">
            <SlidersHorizontal size={18} />
            <div>
              <strong>{entities.length}</strong>
              <span>实体总数</span>
            </div>
          </div>
          <div className="stat-card">
            <EntityIcon domain="light" size={18} />
            <div>
              <strong>{entities.filter((item) => item.domain === 'light' || item.domain === 'switch').length}</strong>
              <span>可控开关</span>
            </div>
          </div>
          <div className="stat-card">
            <EntityIcon domain="sensor" size={18} />
            <div>
              <strong>{entities.filter((item) => item.domain.startsWith('sensor')).length}</strong>
              <span>传感器</span>
            </div>
          </div>
        </div>

        <div className="toolbar">
          <label className="search-box">
            <Search size={15} />
            <input
              placeholder="搜索实体名称、entity_id 或设备"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <select value={domain} onChange={(event) => setDomain(event.target.value)}>
            <option value="all">全部领域</option>
            {DOMAIN_OPTIONS.map((item) => (
              <option key={item} value={item}>
                {DOMAIN_LABELS[item] || item}
              </option>
            ))}
          </select>
          <select value={area} onChange={(event) => setArea(event.target.value)}>
            <option value="all">全部区域</option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.name}
              </option>
            ))}
          </select>
        </div>

        {loading && <div className="empty-state">加载中…</div>}
        {!loading && grouped.length === 0 && <div className="empty-state">没有匹配的实体</div>}

        {grouped.map(([areaName, list]) => (
          <section key={areaName} className="room-section">
            <h3 className="room-title">
              {areaName}
              <span>{list.length} 个实体</span>
            </h3>
            <div className="entity-grid">
              {list.map((entity) => (
                <Link key={entity.entityId} to={`/entities/${encodeURIComponent(entity.entityId)}`} className="entity-card">
                  <span className={`entity-icon domain-${entity.domain}`}>
                    <EntityIcon domain={entity.domain} size={18} />
                  </span>
                  <div className="entity-card-main">
                    <div className="entity-card-head">
                      <strong>{entity.name}</strong>
                      <span className={`entity-state ${entity.state === 'on' || entity.state === 'open' ? 'on' : ''}`}>
                        {formatEntityState(entity.domain, entity.state, entity.unit)}
                      </span>
                    </div>
                    <code>{entity.entityId}</code>
                    <div className="entity-meta">
                      <span>{DOMAIN_LABELS[entity.domain] || entity.domain}</span>
                      <span>{entity.device?.name}</span>
                      <span>{formatTime(entity.lastChanged)}</span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        ))}
      </main>
    </div>
  );
}

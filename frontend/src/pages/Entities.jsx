import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { LayoutGrid, Radio, Rows3, Search, SlidersHorizontal } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import AreaCard from '../components/ha/AreaCard';
import EntityCard from '../components/ha/EntityCard';
import EntityRow from '../components/ha/EntityRow';
import MoreInfoDialog from '../components/ha/MoreInfoDialog';
import ServiceCallDialog from '../components/ha/ServiceCallDialog';
import EntityIcon from '../components/entities/EntityIcon';
import { entityApi, registryApi } from '../api/endpoints';
import { DOMAIN_LABELS } from '../constants/labels';
import { DENSITIES, DENSITY_OPTIONS, isEntityActive } from '../constants/haTokens';
import { useCatalogStore } from '../store/useCatalogStore';

const DOMAIN_OPTIONS = ['light', 'climate', 'cover', 'vacuum', 'sensor', 'binary_sensor', 'humidifier', 'media_player', 'switch'];

export default function Entities() {
  const [entities, setEntities] = useState([]);
  const [areas, setAreas] = useState([]);
  const [devices, setDevices] = useState([]);
  const [mqtt, setMqtt] = useState(null);
  const [query, setQuery] = useState('');
  const [domain, setDomain] = useState('all');
  const [area, setArea] = useState('all');
  const [view, setView] = useState('cards');
  const [density, setDensity] = useState(DENSITIES.comfortable.id);
  const [moreInfo, setMoreInfo] = useState(null);
  const [serviceEntity, setServiceEntity] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const rooms = useCatalogStore((state) => state.rooms);
  const loadCatalog = useCatalogStore((state) => state.load);

  const load = async () => {
    setLoading(true);
    try {
      const [data, status, areaRows, deviceRows] = await Promise.all([
        entityApi.list(),
        entityApi.mqttStatus(),
        registryApi.areas(),
        registryApi.devices(),
      ]);
      setEntities(data.items || []);
      setMqtt(status);
      setAreas(Array.isArray(areaRows) ? areaRows : []);
      setDevices(Array.isArray(deviceRows) ? deviceRows : []);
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

  const areaNames = useMemo(
    () => new Map(areas.map((item) => [item.area_id, item.name])),
    [areas],
  );

  const devicesByArea = useMemo(() => {
    const map = new Map();
    for (const device of devices) {
      const key = device.area_name || areaNames.get(device.area_id) || '未分配区域';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(device);
    }
    return map;
  }, [devices, areaNames]);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>实体</h2>
            <p>按区域聚合设备与实体，查看状态、属性与历史，并可通过 MQTT 或页面控制。</p>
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
          <select
            value={density}
            onChange={(event) => setDensity(event.target.value)}
            aria-label="卡片密度"
            data-testid="density-select"
          >
            {DENSITY_OPTIONS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}密度
              </option>
            ))}
          </select>
          <div className="view-toggle" role="group" aria-label="实体视图">
            <button
              type="button"
              className={view === 'cards' ? 'active' : ''}
              aria-pressed={view === 'cards'}
              onClick={() => setView('cards')}
              data-testid="view-cards"
            >
              <LayoutGrid size={14} /> 卡片
            </button>
            <button
              type="button"
              className={view === 'rows' ? 'active' : ''}
              aria-pressed={view === 'rows'}
              onClick={() => setView('rows')}
              data-testid="view-rows"
            >
              <Rows3 size={14} /> 列表
            </button>
          </div>
        </div>

        {loading && <div className="empty-state">加载中…</div>}
        {!loading && grouped.length === 0 && <div className="empty-state">没有匹配的实体</div>}

        {grouped.map(([areaName, list]) => {
          const areaDevices = devicesByArea.get(areaName) || [];
          const activeCount = list.filter(isEntityActive).length;
          return (
            <AreaCard key={areaName} name={areaName} count={list.length} variant="section">
              <div className="area-summary">
                <span>{areaDevices.length} 台设备</span>
                <span>{activeCount} 个运行中实体</span>
              </div>
              {areaDevices.length > 0 && (
                <div className="area-device-chips">
                  {areaDevices.map((device) => (
                    <Link
                      key={device.id}
                      to={`/devices/${device.id}`}
                      className="entity-chip"
                      data-testid={`area-device-${device.id}`}
                    >
                      {device.name} · {device.platform}
                    </Link>
                  ))}
                </div>
              )}
              {view === 'cards' ? (
                <div className="entity-grid" data-density={density}>
                  {list.map((entity) => (
                    <EntityCard
                      key={entity.entityId}
                      entity={entity}
                      density={density}
                      onOpen={setMoreInfo}
                      onService={setServiceEntity}
                    />
                  ))}
                </div>
              ) : (
                <div className="entity-rows" data-density={density}>
                  {list.map((entity) => (
                    <EntityRow key={entity.entityId} entity={entity} density={density} />
                  ))}
                </div>
              )}
            </AreaCard>
          );
        })}
        {moreInfo && (
          <MoreInfoDialog
            entity={moreInfo}
            onClose={() => setMoreInfo(null)}
            onUpdated={(updated) =>
              setEntities((items) =>
                items.map((item) => (item.entityId === updated.entityId ? updated : item)),
              )
            }
          />
        )}
        {serviceEntity && (
          <ServiceCallDialog
            entity={serviceEntity}
            onClose={() => setServiceEntity(null)}
            onSuccess={load}
          />
        )}
      </main>
    </div>
  );
}

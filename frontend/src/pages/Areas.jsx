import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Boxes, Map as MapIcon, RefreshCw, SlidersHorizontal } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import AreaCard from '../components/ha/AreaCard';
import EntityCard from '../components/ha/EntityCard';
import MoreInfoDialog from '../components/ha/MoreInfoDialog';
import ServiceCallDialog from '../components/ha/ServiceCallDialog';
import { registryApi, stateApi } from '../api/endpoints';
import { isEntityActive } from '../constants/haTokens';
import { buildStateMap, groupEntitiesByArea, registryEntityToCard } from '../utils/registry';

export default function Areas() {
  const [areas, setAreas] = useState([]);
  const [devices, setDevices] = useState([]);
  const [entities, setEntities] = useState([]);
  const [states, setStates] = useState(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [moreInfo, setMoreInfo] = useState(null);
  const [serviceEntity, setServiceEntity] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const [areaData, deviceData, entityData, stateData] = await Promise.all([
        registryApi.areas(),
        registryApi.devices(),
        registryApi.entities(),
        stateApi.list(),
      ]);
      setAreas(areaData);
      setDevices(deviceData);
      setEntities(entityData);
      setStates(buildStateMap(stateData));
      setError('');
    } catch (err) {
      setError(err.detail || '区域数据加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const deviceMap = useMemo(
    () => new Map(devices.map((device) => [device.id, device])),
    [devices],
  );
  const groups = useMemo(() => groupEntitiesByArea(entities, devices), [entities, devices]);
  const areaNames = useMemo(
    () => new Map(areas.map((area) => [area.area_id, area.name])),
    [areas],
  );

  const cardsByGroup = useMemo(() => {
    const map = new Map();
    for (const [key, group] of groups) {
      map.set(
        key,
        group.entities.map((entity) =>
          registryEntityToCard(entity, states.get(entity.entity_id), deviceMap.get(entity.device_id)),
        ),
      );
    }
    return map;
  }, [groups, states, deviceMap]);

  const allCards = useMemo(
    () => [...cardsByGroup.values()].flat(),
    [cardsByGroup],
  );
  const activeCount = allCards.filter(isEntityActive).length;

  const onUpdated = (updated) => {
    setStates((previous) => {
      const next = new Map(previous);
      next.set(updated.entityId, {
        entity_id: updated.entityId,
        state: updated.state,
        attributes: updated.attributes,
        last_changed: updated.lastChanged,
        last_reported: updated.lastReported,
      });
      return next;
    });
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>区域</h2>
            <p>按区域聚合设备与实体，快速进入设备详情或查看实体信息。</p>
          </div>
          <div className="heading-actions">
            <button className="btn-ghost" onClick={load} data-testid="areas-refresh">
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="stat-row">
          <div className="stat-card">
            <MapIcon size={18} />
            <div>
              <strong>{areas.length}</strong>
              <span>区域</span>
            </div>
          </div>
          <div className="stat-card">
            <SlidersHorizontal size={18} />
            <div>
              <strong>{devices.length}</strong>
              <span>设备</span>
            </div>
          </div>
          <div className="stat-card">
            <Boxes size={18} />
            <div>
              <strong>{entities.length}</strong>
              <span>实体</span>
            </div>
          </div>
          <div className="stat-card">
            <span className="status-led on" />
            <div>
              <strong>{activeCount}</strong>
              <span>运行中</span>
            </div>
          </div>
        </div>

        {loading && <div className="empty-state">加载中…</div>}
        {!loading && groups.size === 0 && <div className="empty-state">暂无区域数据</div>}

        <div className="area-index-grid">
          {[...groups.entries()].map(([key, group]) => {
            const cards = cardsByGroup.get(key) || [];
            return (
              <AreaCard
                key={key}
                name={areaNames.get(key) || '未分配区域'}
                count={cards.length}
              >
                <div className="area-summary">
                  <span>{group.devices.length} 台设备</span>
                  <span>{cards.filter(isEntityActive).length} 个运行中实体</span>
                </div>
                {group.devices.length > 0 && (
                  <div className="area-device-chips">
                    {group.devices.map((device) => (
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
                {cards.length > 0 ? (
                  <div className="entity-grid">
                    {cards.map((card) => (
                      <EntityCard
                        key={card.entityId}
                        entity={card}
                        onOpen={setMoreInfo}
                        onService={setServiceEntity}
                      />
                    ))}
                  </div>
                ) : (
                  <div className="muted">该区域暂无实体</div>
                )}
              </AreaCard>
            );
          })}
        </div>

        {moreInfo && (
          <MoreInfoDialog
            entity={moreInfo}
            onClose={() => setMoreInfo(null)}
            onUpdated={onUpdated}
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

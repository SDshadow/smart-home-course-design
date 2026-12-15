import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Boxes, Map as MapIcon, RefreshCw, SlidersHorizontal } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import EntityCard from '../components/ha/EntityCard';
import MoreInfoDialog from '../components/ha/MoreInfoDialog';
import ServiceCallDialog from '../components/ha/ServiceCallDialog';
import { registryApi, stateApi } from '../api/endpoints';
import { buildStateMap, registryEntityToCard } from '../utils/registry';

export default function DeviceDetail() {
  const { deviceId } = useParams();
  const [device, setDevice] = useState(null);
  const [entities, setEntities] = useState([]);
  const [states, setStates] = useState(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notFound, setNotFound] = useState(false);
  const [moreInfo, setMoreInfo] = useState(null);
  const [serviceEntity, setServiceEntity] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [deviceData, entityData, stateData] = await Promise.all([
        registryApi.devices(),
        registryApi.entities({ deviceId }),
        stateApi.list(),
      ]);
      const match = deviceData.find((item) => String(item.id) === String(deviceId));
      setDevice(match || null);
      setNotFound(!match);
      setEntities(entityData);
      setStates(buildStateMap(stateData));
      setError('');
    } catch (err) {
      setError(err.detail || '设备详情加载失败');
    } finally {
      setLoading(false);
    }
  }, [deviceId]);

  useEffect(() => {
    load();
  }, [load]);

  const cards = useMemo(
    () =>
      entities.map((entity) =>
        registryEntityToCard(entity, states.get(entity.entity_id), device),
      ),
    [entities, states, device],
  );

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

  if (loading && !device) {
    return (
      <div className="app-page">
        <AppNav />
        <main className="page-body">
          <div className="empty-state">加载中…</div>
        </main>
      </div>
    );
  }

  if (notFound || !device) {
    return (
      <div className="app-page">
        <AppNav />
        <main className="page-body">
          <Link to="/devices" className="back-link">
            <ArrowLeft size={14} /> 返回设备中心
          </Link>
          {error && <div className="alert error">{error}</div>}
          <div className="empty-state">设备不存在或已被删除</div>
        </main>
      </div>
    );
  }

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <Link to="/devices" className="back-link">
          <ArrowLeft size={14} /> 返回设备中心
        </Link>

        <div className="page-heading">
          <div>
            <h2>{device.name}</h2>
            <p>
              {device.model || device.type_key} · {device.area_name || '未分配区域'}
            </p>
          </div>
          <div className="heading-actions">
            <span className={`online-dot ${device.online ? 'on' : 'off'}`}>
              {device.online ? '在线' : '离线'}
            </span>
            <button className="btn-ghost" onClick={load} data-testid="device-refresh">
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="stat-row">
          <div className="stat-card">
            <MapIcon size={18} />
            <div>
              <strong>{device.area_name || '未分配'}</strong>
              <span>区域</span>
            </div>
          </div>
          <div className="stat-card">
            <SlidersHorizontal size={18} />
            <div>
              <strong>{device.platform}</strong>
              <span>平台</span>
            </div>
          </div>
          <div className="stat-card">
            <Boxes size={18} />
            <div>
              <strong>{cards.length}</strong>
              <span>实体</span>
            </div>
          </div>
        </div>

        <div className="device-detail-grid">
          <section className="panel">
            <h3>设备信息</h3>
            <dl className="info-list" data-testid="device-info">
              <dt>设备 ID</dt>
              <dd>{device.id}</dd>
              <dt>区域</dt>
              <dd>
                {device.area_id ? (
                  <Link to="/entities">{device.area_name}</Link>
                ) : (
                  '未分配'
                )}
              </dd>
              <dt>平台</dt>
              <dd>{device.platform}</dd>
              <dt>型号</dt>
              <dd>{device.model || '--'}</dd>
              <dt>型号 ID</dt>
              <dd>{device.model_id || '--'}</dd>
              <dt>制造商</dt>
              <dd>{device.manufacturer || '--'}</dd>
              <dt>对象 ID</dt>
              <dd>{device.object_id || '--'}</dd>
              <dt>identifiers</dt>
              <dd>
                {(device.identifiers || []).length === 0
                  ? '--'
                  : device.identifiers.map((pair) => pair.join(':')).join('、')}
              </dd>
            </dl>
          </section>

          <section className="panel">
            <h3>实体</h3>
            {cards.length === 0 ? (
              <div className="muted">该设备暂无实体</div>
            ) : (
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
            )}
          </section>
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

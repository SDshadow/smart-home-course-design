import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Copy, Radio, RefreshCw, Wrench } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import EntityIcon from '../components/entities/EntityIcon';
import Sparkline from '../components/devices/Sparkline';
import {
  MoreInfoAttributes,
  MoreInfoControls,
  MoreInfoHistory,
} from '../components/ha/EntityMoreInfo';
import ServiceCallDialog from '../components/ha/ServiceCallDialog';
import { entityApi } from '../api/endpoints';
import { formatTime } from '../api/client';
import { DOMAIN_LABELS, formatEntityState } from '../constants/labels';

export default function EntityDetail() {
  const { entityId: rawId } = useParams();
  const entityId = decodeURIComponent(rawId || '');
  const [entity, setEntity] = useState(null);
  const [history, setHistory] = useState([]);
  const [stats, setStats] = useState(null);
  const [range, setRange] = useState(24);
  const [mqtt, setMqtt] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [serviceOpen, setServiceOpen] = useState(false);
  const [copied, setCopied] = useState('');

  const load = async () => {
    try {
      const [detail, rows, statistics, status] = await Promise.all([
        entityApi.get(entityId),
        entityApi.history(entityId, 200),
        entityApi.statistics(entityId, range, 5),
        entityApi.mqttStatus(),
      ]);
      setEntity(detail);
      setHistory(rows);
      setStats(statistics);
      setMqtt(status);
      setError('');
    } catch (err) {
      setError(err.detail || '实体加载失败');
    }
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 12000);
    return () => window.clearInterval(timer);
  }, [entityId, range]);

  const send = async (service, data = {}) => {
    setBusy(true);
    setError('');
    try {
      const result = await entityApi.command(entityId, service, data);
      setEntity(result.entity);
      await load();
    } catch (err) {
      setError(err.detail || '服务调用失败');
    } finally {
      setBusy(false);
    }
  };

  const copy = async (label, text) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
      window.setTimeout(() => setCopied(''), 1500);
    } catch {
      /* clipboard may be unavailable */
    }
  };

  const numericHistory = useMemo(
    () => history.map((row) => Number(row.state)).filter((value) => !Number.isNaN(value)),
    [history],
  );
  const isNumeric = numericHistory.length >= 2;

  if (!entity) {
    return (
      <div className="app-page">
        <AppNav />
        <main className="page-body">
          {error && <div className="alert error">{error}</div>}
          {!error && <div className="empty-state">加载中…</div>}
        </main>
      </div>
    );
  }

  const stateText = formatEntityState(entity.domain, entity.state, entity.unit);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <Link to="/entities" className="back-link">
          <ArrowLeft size={14} /> 返回实体列表
        </Link>

        <div className="entity-detail-head">
          <div className="entity-detail-title">
            <span className={`entity-icon large domain-${entity.domain}`}>
              <EntityIcon domain={entity.domain} size={24} />
            </span>
            <div>
              <h2>{entity.name}</h2>
              <code>{entity.entityId}</code>
            </div>
          </div>
          <div className="heading-actions">
            <span className={`online-dot ${entity.available ? 'on' : ''}`}>
              {entity.available ? '可用' : '不可用'}
            </span>
            <button className="btn-ghost" onClick={() => setServiceOpen(true)} data-testid="open-service-call">
              <Wrench size={14} /> 调用服务
            </button>
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="entity-detail-grid">
          <section className="panel entity-state-panel">
            <div className="entity-state-hero">
              <span className={`entity-state-big ${entity.state === 'on' || entity.state === 'open' ? 'on' : ''}`}>
                {stateText}
              </span>
              {entity.unit && <span className="entity-unit">{entity.unit}</span>}
            </div>
            <div className="entity-meta-grid">
              <div>
                <span>领域</span>
                <strong>{DOMAIN_LABELS[entity.domain] || entity.domain}</strong>
              </div>
              <div>
                <span>区域</span>
                <strong>{entity.device?.areaName || '未分配'}</strong>
              </div>
              <div>
                <span>设备</span>
                <strong>{entity.device?.name || '--'}</strong>
              </div>
              <div>
                <span>状态变化</span>
                <strong>{formatTime(entity.lastChanged)}</strong>
              </div>
              <div>
                <span>最近上报</span>
                <strong>{formatTime(entity.lastReported)}</strong>
              </div>
            </div>
          </section>

          <section className="panel">
            <h3>控制</h3>
            <MoreInfoControls detail={entity} busy={busy} onCommand={send} />
          </section>
        </div>

        <div className="entity-detail-grid">
          <section className="panel">
            <h3>属性</h3>
            <MoreInfoAttributes detail={entity} exclude={['friendly_name']} />
          </section>

          <section className="panel">
            <h3>MQTT</h3>
            <div className={`mqtt-status ${mqtt?.connected ? 'on' : 'off'}`}>
              <Radio size={14} />
              {mqtt?.connected ? `已连接 ${mqtt.host}:${mqtt.port}` : 'MQTT 未连接'}
            </div>
            {[
              ['状态主题', entity.topics.state],
              ['命令主题', entity.topics.command],
              ['配置主题', entity.topics.config],
            ].map(([label, topic]) => (
              <div key={label} className="mqtt-topic">
                <span>{label}</span>
                <code>{topic}</code>
                <button className="btn-icon" title="复制" onClick={() => copy(label, topic)}>
                  {copied === label ? <Check size={14} /> : <Copy size={14} />}
                </button>
              </div>
            ))}
            <p className="hint">
              命令示例：向命令主题发布 <code>{'{"service":"turn_on","data":{}}'}</code>
            </p>
          </section>
        </div>

        <section className="panel">
          <h3>历史</h3>
          {isNumeric ? (
            <div className="chart-block">
              <MoreInfoHistory
                detail={entity}
                history={history}
                width={560}
                height={90}
              />
            </div>
          ) : (
            <div className="state-timeline">
              {history.slice(-20).reverse().map((row, index) => (
                <div key={`${row.ts}-${index}`} className="state-timeline-row">
                  <span>{formatTime(row.ts)}</span>
                  <strong>{formatEntityState(entity.domain, row.state, entity.unit)}</strong>
                  <em>{row.source}</em>
                </div>
              ))}
              {history.length === 0 && <div className="muted">暂无历史记录</div>}
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-heading-inline">
            <h3>统计</h3>
            <select value={range} onChange={(event) => setRange(Number(event.target.value))}>
              <option value={1}>最近 1 小时</option>
              <option value={6}>最近 6 小时</option>
              <option value={24}>最近 24 小时</option>
              <option value={168}>最近 7 天</option>
            </select>
          </div>
          {stats?.numeric ? (
            <>
              <div className="stat-row">
                <div className="stat-card">
                  <div>
                    <strong>{stats.stats.min}{stats.unit || ''}</strong>
                    <span>最小值</span>
                  </div>
                </div>
                <div className="stat-card">
                  <div>
                    <strong>{stats.stats.max}{stats.unit || ''}</strong>
                    <span>最大值</span>
                  </div>
                </div>
                <div className="stat-card">
                  <div>
                    <strong>{stats.stats.mean}{stats.unit || ''}</strong>
                    <span>平均值</span>
                  </div>
                </div>
              </div>
              <div className="chart-block">
                <span>每 {stats.bucketMinutes} 分钟平均值</span>
                <Sparkline
                  points={stats.points.map((point) => point.mean)}
                  unit={stats.unit || ''}
                  color="#38bdf8"
                  width={560}
                  height={90}
                />
              </div>
            </>
          ) : (
            <div className="muted">该实体不是数值型，暂无统计聚合。</div>
          )}
        </section>

        {serviceOpen && (
          <ServiceCallDialog
            entity={entity}
            onClose={() => setServiceOpen(false)}
            onSuccess={load}
          />
        )}
      </main>
    </div>
  );
}

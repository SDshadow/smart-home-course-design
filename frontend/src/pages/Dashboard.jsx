import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDown,
  ArrowUp,
  Bolt,
  Droplets,
  Gauge,
  GripVertical,
  LayoutGrid,
  Play,
  RefreshCw,
  Thermometer,
  Users,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import EntityIcon from '../components/entities/EntityIcon';
import { dashboardApi, entityApi, envApi, sceneApi, automationV2Api } from '../api/endpoints';
import { formatEntityState } from '../constants/labels';
import { formatTime } from '../api/client';
import { useAuthStore } from '../store/useAuthStore';
import { can } from '../utils/permissions';
import {
  DASHBOARD_SECTIONS,
  defaultLayout,
  moveSection,
  normalizeLayout,
  reorderSection,
  sectionLabel,
  toggleSection,
} from '../utils/dashboardLayout';

const CONTROL_DOMAINS = new Set(['light', 'switch', 'cover', 'climate', 'humidifier', 'media_player']);

function EntityTile({ entity, busy, readOnly, onToggle }) {
  const controllable = CONTROL_DOMAINS.has(entity.domain);
  const active = entity.state === 'on' || entity.state === 'open';
  return (
    <div className={`dash-entity ${active ? 'active' : ''}`}>
      <Link to={`/entities/${encodeURIComponent(entity.entityId)}`} className="dash-entity-main">
        <span className={`entity-icon domain-${entity.domain}`}>
          <EntityIcon domain={entity.domain} size={17} />
        </span>
        <div>
          <strong>{entity.name}</strong>
          <span>{formatEntityState(entity.domain, entity.state, entity.unit)}</span>
        </div>
      </Link>
      {controllable && (
        <button
          className={`switch ${active ? 'on' : ''}`}
          disabled={busy || readOnly}
          title={readOnly ? '访客仅可查看' : undefined}
          onClick={() => onToggle(entity, active)}
          aria-pressed={active}
          data-testid={`entity-toggle-${entity.entityId}`}
        >
          <span className="switch-knob" />
        </button>
      )}
    </div>
  );
}

export default function Dashboard() {
  const user = useAuthStore((state) => state.user);
  const canControl = can(user, 'control');
  const canEdit = can(user, 'edit');
  const [entities, setEntities] = useState([]);
  const [scenes, setScenes] = useState([]);
  const [automations, setAutomations] = useState([]);
  const [env, setEnv] = useState({ rooms: [] });
  const [busyEntity, setBusyEntity] = useState(null);
  const [sceneStatus, setSceneStatus] = useState('');
  const [error, setError] = useState('');
  const [layout, setLayout] = useState(defaultLayout);
  const [draftLayout, setDraftLayout] = useState(defaultLayout);
  const [showLayout, setShowLayout] = useState(false);
  const [savingLayout, setSavingLayout] = useState(false);
  const [dragIndex, setDragIndex] = useState(null);
  const [dropTarget, setDropTarget] = useState(null);

  const load = async () => {
    try {
      const [entityData, sceneData, automationData, envData] = await Promise.all([
        entityApi.list(),
        sceneApi.list(),
        automationV2Api.list(),
        envApi.latest(),
      ]);
      setEntities(entityData.items);
      setScenes(sceneData);
      setAutomations(automationData);
      setEnv(envData);
      setError('');
    } catch (err) {
      setError(err.detail || '概览加载失败');
    }
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 10000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    dashboardApi
      .layout()
      .then((response) => setLayout(normalizeLayout(response.data)))
      .catch(() => {});
  }, []);

  const openLayoutEditor = () => {
    setDraftLayout(layout);
    setShowLayout(true);
  };

  const saveLayout = async () => {
    setSavingLayout(true);
    try {
      const response = await dashboardApi.saveLayout(draftLayout);
      const normalized = normalizeLayout(response.data);
      setLayout(normalized);
      setDraftLayout(normalized);
      setShowLayout(false);
    } catch (err) {
      setError(err.detail || '布局保存失败');
    } finally {
      setSavingLayout(false);
    }
  };

  const toggle = async (entity, active) => {
    if (!canControl) return;
    setBusyEntity(entity.entityId);
    try {
      const result = await entityApi.command(entity.entityId, active ? 'turn_off' : 'turn_on');
      setEntities((items) =>
        items.map((item) => (item.entityId === entity.entityId ? result.entity : item)),
      );
    } catch (err) {
      setError(err.detail || '控制失败');
    } finally {
      setBusyEntity(null);
    }
  };

  const runScene = async (scene) => {
    if (!canControl) return;
    setSceneStatus(`正在执行 ${scene.name}…`);
    try {
      const result = await sceneApi.run(scene.id);
      setSceneStatus(`${scene.name} 已触发（Run #${result.runId}）`);
      load();
    } catch (err) {
      setSceneStatus('');
      setError(err.detail || '场景执行失败');
    }
  };

  const grouped = useMemo(() => {
    const map = new Map();
    for (const entity of entities) {
      const key = entity.device?.areaName || '未分配区域';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(entity);
    }
    return [...map.entries()];
  }, [entities]);

  const living = env.rooms?.find((room) => room.roomName === '客厅') || env.rooms?.[0];
  const activeCount = entities.filter(
    (entity) => entity.state === 'on' || entity.state === 'open',
  ).length;
  const enabledAutomations = automations.filter((item) => item.enabled).length;

  const blocks = {
    stats: (
      <div className="stat-row">
        <div className="stat-card">
          <Gauge size={18} />
          <div>
            <strong>{entities.length}</strong>
            <span>实体总数</span>
          </div>
        </div>
        <div className="stat-card">
          <span className="status-led on" />
          <div>
            <strong>{activeCount}</strong>
            <span>运行中</span>
          </div>
        </div>
        <div className="stat-card">
          <Thermometer size={18} />
          <div>
            <strong>{living?.temperature ?? '--'}℃</strong>
            <span>客厅温度</span>
          </div>
        </div>
        <div className="stat-card">
          <Droplets size={18} />
          <div>
            <strong>{living?.humidity ?? '--'}%</strong>
            <span>客厅湿度</span>
          </div>
        </div>
        <div className="stat-card">
          <Users size={18} />
          <div>
            <strong>{living?.occupancy ? '有人' : '无人'}</strong>
            <span>客厅存在</span>
          </div>
        </div>
        <div className="stat-card">
          <Bolt size={18} />
          <div>
            <strong>{enabledAutomations}</strong>
            <span>启用自动化</span>
          </div>
        </div>
      </div>
    ),
    scenes: (
      <section className="panel">
        <div className="panel-heading-inline">
          <h3>快捷场景</h3>
          {sceneStatus && <span className="muted">{sceneStatus}</span>}
        </div>
        <div className="dash-scenes">
          {scenes.map((scene) => (
            <button key={scene.id} className="dash-scene" disabled={!scene.enabled || !canControl} onClick={() => runScene(scene)}>
              <Play size={14} />
              <span>
                <strong>{scene.name}</strong>
                <small>{scene.description}</small>
              </span>
            </button>
          ))}
        </div>
      </section>
    ),
    areas: (
      <div className="dash-areas">
        {grouped.map(([areaName, list]) => (
          <section key={areaName} className="panel dash-area">
            <div className="panel-heading-inline">
              <h3>{areaName}</h3>
              <span className="muted">{list.length} 个实体</span>
            </div>
            <div className="dash-entity-grid">
              {list.map((entity) => (
                <EntityTile
                  key={entity.entityId}
                  entity={entity}
                  busy={busyEntity === entity.entityId}
                  readOnly={!canControl}
                  onToggle={toggle}
                />
              ))}
            </div>
          </section>
        ))}
      </div>
    ),
    automations: (
      <section className="panel">
        <div className="panel-heading-inline">
          <h3>自动化</h3>
          <Link to="/automations" className="link-button">
            查看全部
          </Link>
        </div>
        <div className="dash-automations">
          {automations.map((automation) => (
            <div key={automation.id} className="dash-automation">
              <span className={`status-led ${automation.enabled ? 'on' : 'off'}`} />
              <div>
                <strong>{automation.name}</strong>
                <span>上次触发：{formatTime(automation.lastTriggered)}</span>
              </div>
              <span className={`entity-state ${automation.enabled ? 'on' : ''}`}>
                {automation.enabled ? '启用' : '停用'}
              </span>
            </div>
          ))}
        </div>
      </section>
    ),
  };


  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>概览</h2>
            <p>按区域查看实体状态，一键执行场景，快速掌握家庭运行情况。</p>
          </div>
          <div className="heading-actions">
            <span className="live-banner on">
              <Gauge size={15} /> 实时概览
            </span>
            {canEdit && (
              <button className="btn-ghost" onClick={openLayoutEditor} data-testid="open-layout-editor">
                <LayoutGrid size={14} /> 布局
              </button>
            )}
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {!canControl && (
          <div className="alert info" data-testid="guest-notice">
            访客模式：可查看概览与实体状态，设备控制、场景执行和布局编辑已禁用。
          </div>
        )}

        {error && <div className="alert error">{error}</div>}

        {showLayout && (
          <section className="panel dashboard-layout-editor" data-testid="layout-editor">
            <div className="panel-heading-inline">
              <h3>布局设置</h3>
              <div className="heading-actions">
                <button
                  className="btn-primary"
                  onClick={saveLayout}
                  disabled={savingLayout}
                  data-testid="save-layout"
                >
                  {savingLayout ? '保存中…' : '保存布局'}
                </button>
                <button className="btn-ghost" onClick={() => setShowLayout(false)}>
                  取消
                </button>
              </div>
            </div>
            <p className="muted">
              勾选显示区块；拖拽左侧手柄或使用上下箭头调整顺序，点击「保存布局」后生效。
            </p>
            <ul className="layout-list">
              {draftLayout.sections.map((section, index) => {
                const meta = DASHBOARD_SECTIONS.find((item) => item.id === section.id);
                const className = [
                  dragIndex === index ? 'dragging' : '',
                  dropTarget === index && dragIndex !== index ? 'drop-target' : '',
                ]
                  .filter(Boolean)
                  .join(' ');
                return (
                  <li
                    key={section.id}
                    data-testid={`layout-item-${section.id}`}
                    className={className}
                    onDragOver={(event) => {
                      if (dragIndex === null) return;
                      event.preventDefault();
                      event.dataTransfer.dropEffect = 'move';
                      setDropTarget(index);
                    }}
                    onDrop={(event) => {
                      event.preventDefault();
                      if (dragIndex !== null) {
                        setDraftLayout((previous) =>
                          reorderSection(previous, dragIndex, index),
                        );
                      }
                      setDragIndex(null);
                      setDropTarget(null);
                    }}
                    onDragLeave={(event) => {
                      if (!event.currentTarget.contains(event.relatedTarget)) {
                        setDropTarget((previous) => (previous === index ? null : previous));
                      }
                    }}
                  >
                    <span
                      className="layout-drag-handle"
                      draggable
                      onDragStart={(event) => {
                        setDragIndex(index);
                        event.dataTransfer.effectAllowed = 'move';
                        event.dataTransfer.setData('text/plain', section.id);
                      }}
                      onDragEnd={() => {
                        setDragIndex(null);
                        setDropTarget(null);
                      }}
                      aria-label="拖拽排序"
                      title="拖拽排序"
                      data-testid={`layout-drag-${section.id}`}
                    >
                      <GripVertical size={14} />
                    </span>
                    <label>
                      <input
                        type="checkbox"
                        checked={section.visible}
                        onChange={(event) =>
                          setDraftLayout((previous) =>
                            toggleSection(previous, section.id, event.target.checked),
                          )
                        }
                        data-testid={`layout-visible-${section.id}`}
                      />
                      <span>
                        <strong>{sectionLabel(section.id)}</strong>
                        <small>{meta?.hint}</small>
                      </span>
                    </label>
                    <div className="heading-actions">
                      <button
                        className="btn-ghost"
                        disabled={index === 0}
                        onClick={() =>
                          setDraftLayout((previous) => moveSection(previous, index, -1))
                        }
                        aria-label="上移区块"
                        data-testid={`layout-up-${section.id}`}
                      >
                        <ArrowUp size={13} />
                      </button>
                      <button
                        className="btn-ghost"
                        disabled={index === draftLayout.sections.length - 1}
                        onClick={() =>
                          setDraftLayout((previous) => moveSection(previous, index, 1))
                        }
                        aria-label="下移区块"
                        data-testid={`layout-down-${section.id}`}
                      >
                        <ArrowDown size={13} />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        {layout.sections
          .filter((section) => section.visible)
          .map((section) => (
            <React.Fragment key={section.id}>{blocks[section.id]}</React.Fragment>
          ))}
      </main>
    </div>
  );
}

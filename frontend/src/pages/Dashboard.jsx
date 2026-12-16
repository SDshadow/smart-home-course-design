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
  Wifi,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import AreaCard from '../components/ha/AreaCard';
import EntityCard from '../components/ha/EntityCard';
import MoreInfoDialog from '../components/ha/MoreInfoDialog';
import {
  BarSpark,
  EnergyFlowChart,
  RadialGauge,
  SparklineChart,
} from '../components/dashboard/OverviewCharts';
import { LensProgress } from '../components/lens/LensComponents';
import {
  automationV2Api,
  dashboardApi,
  deviceApi,
  entityApi,
  envApi,
  sceneApi,
} from '../api/endpoints';
import { formatTime } from '../api/client';
import { useAuthStore } from '../store/useAuthStore';
import { can } from '../utils/permissions';
import { buildOverviewMetrics, formatUpdatedAt } from '../utils/overviewMetrics';
import {
  DASHBOARD_SECTIONS,
  applyCardLayout,
  defaultLayout,
  moveCard,
  moveSection,
  normalizeLayout,
  orderCardIds,
  reorderSection,
  sectionLabel,
  toggleCard,
  toggleSection,
} from '../utils/dashboardLayout';

export default function Dashboard() {
  const user = useAuthStore((state) => state.user);
  const canControl = can(user, 'control');
  const canEdit = can(user, 'edit');
  const [entities, setEntities] = useState([]);
  const [scenes, setScenes] = useState([]);
  const [automations, setAutomations] = useState([]);
  const [env, setEnv] = useState({ rooms: [] });
  const [envHistory, setEnvHistory] = useState([]);
  const [devices, setDevices] = useState([]);
  const [clock, setClock] = useState(() => new Date());
  const [busyEntity, setBusyEntity] = useState(null);
  const [moreInfo, setMoreInfo] = useState(null);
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
      const [entityData, sceneData, automationData, envData, deviceData] = await Promise.all([
        entityApi.list(),
        sceneApi.list(),
        automationV2Api.list(),
        envApi.latest(),
        deviceApi.list().catch(() => ({ items: [] })),
      ]);
      setEntities(entityData.items || []);
      setScenes(Array.isArray(sceneData) ? sceneData : []);
      setAutomations(Array.isArray(automationData) ? automationData : []);
      setEnv(envData || { rooms: [] });
      setDevices(Array.isArray(deviceData?.items) ? deviceData.items : Array.isArray(deviceData) ? deviceData : []);
      const rooms = Array.isArray(envData?.rooms) ? envData.rooms : [];
      const livingRoom = rooms.find((room) => room.roomName === '客厅') || rooms[0];
      if (livingRoom?.roomId) {
        const history = await envApi.history(livingRoom.roomId, 48).catch(() => []);
        setEnvHistory(Array.isArray(history) ? history : []);
      } else {
        setEnvHistory([]);
      }
      setClock(new Date());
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
    for (const entity of applyCardLayout(entities, layout.cards)) {
      const key = entity.device?.areaName || '未分配区域';
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(entity);
    }
    return [...map.entries()];
  }, [entities, layout.cards]);

  const allEntityIds = useMemo(
    () => entities.map((entity) => entity.entityId),
    [entities],
  );
  const orderedDraftEntities = useMemo(() => {
    const byId = new Map(entities.map((entity) => [entity.entityId, entity]));
    return orderCardIds(allEntityIds, draftLayout.cards.order)
      .map((id) => byId.get(id))
      .filter(Boolean);
  }, [entities, allEntityIds, draftLayout.cards.order]);

  const living = env.rooms?.find((room) => room.roomName === '客厅') || env.rooms?.[0];
  const activeCount = entities.filter(
    (entity) => entity.state === 'on' || entity.state === 'open',
  ).length;
  const enabledAutomations = automations.filter((item) => item.enabled).length;
  const metrics = useMemo(
    () => buildOverviewMetrics({ env, envHistory, devices, now: clock }),
    [env, envHistory, devices, clock],
  );
  const onlineDevices = devices.filter((device) => device.online !== false).length;
  const onlineTotal = devices.length || metrics.wifi.connected;
  const onlineRate = onlineTotal
    ? Math.round((onlineDevices / onlineTotal) * 100)
    : 100;

  const blocks = {
    stats: (
      <div className="ov-dashboard" data-testid="overview-dashboard">
        <div className="stat-row ov-stat-strip">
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

        <div className="ov-meter-grid" data-testid="overview-meters">
          <article className="ov-meter-card" data-testid="meter-card-water">
            <header className="ov-meter-head">
              <span className="ov-meter-icon icon-water">
                <Droplets size={16} />
              </span>
              <div>
                <h3>水表</h3>
                <p>今日用水</p>
              </div>
              <span className="ov-chip">{metrics.water.status}</span>
            </header>
            <div className="ov-meter-value">
              <strong>{metrics.water.totalM3}</strong>
              <span>m³ 累计</span>
            </div>
            <div className="ov-chart-box">
              <BarSpark
                values={metrics.water.hourly}
                color="#6fa8e6"
                highlight="#2f9e6a"
                height={76}
                uid="water"
              />
              <div className="ov-chart-axis">
                <span>00:00</span>
                <span>12:00</span>
                <span>23:00</span>
              </div>
            </div>
            <footer className="ov-meter-foot">
              <span>
                今日 <b>{metrics.water.todayM3} m³</b>
              </span>
              <span>
                高峰 <b>{metrics.water.peakHour}</b>
              </span>
            </footer>
          </article>

          <article className="ov-meter-card" data-testid="meter-card-electric">
            <header className="ov-meter-head">
              <span className="ov-meter-icon icon-electric">
                <Bolt size={16} />
              </span>
              <div>
                <h3>电表</h3>
                <p>今日用电</p>
              </div>
              <span className="ov-chip">{metrics.electric.status}</span>
            </header>
            <div className="ov-meter-value">
              <strong>{metrics.electric.todayKwh}</strong>
              <span>kWh 今日</span>
            </div>
            <div className="ov-chart-box">
              <SparklineChart
                values={metrics.electric.hourly}
                color="#e2b54e"
                height={76}
                uid="electric"
                unit="kWh"
              />
              <div className="ov-chart-axis">
                <span>00:00</span>
                <span>12:00</span>
                <span>23:00</span>
              </div>
            </div>
            <footer className="ov-meter-foot">
              <span>
                实时 <b>{metrics.electric.currentW} W</b>
              </span>
              <span>
                电费 <b>¥{metrics.electric.cost}</b>
              </span>
            </footer>
          </article>

          <article className="ov-meter-card" data-testid="meter-card-wifi">
            <header className="ov-meter-head">
              <span className="ov-meter-icon icon-wifi">
                <Wifi size={16} />
              </span>
              <div>
                <h3>WiFi</h3>
                <p>{metrics.wifi.ssid}</p>
              </div>
              <span className="ov-chip">{metrics.wifi.status}</span>
            </header>
            <div className="ov-wifi-body">
              <RadialGauge
                value={metrics.wifi.quality}
                max={100}
                size={78}
                stroke={7}
                color="#2f9e6a"
              >
                <span className="ov-gauge-copy">
                  <b>{metrics.wifi.quality}</b>
                  <small>%</small>
                </span>
              </RadialGauge>
              <div className="ov-wifi-stats">
                <strong>{metrics.wifi.signalDbm} dBm</strong>
                <span>{metrics.wifi.connected} 台在线</span>
                <span>延迟 {metrics.wifi.latencyMs} ms</span>
              </div>
            </div>
            <div className="ov-chart-box ov-chart-compact">
              <SparklineChart
                values={metrics.wifi.series}
                color="#5b9cf5"
                height={48}
                uid="wifi"
                unit="dBm"
                grid={false}
              />
            </div>
            <footer className="ov-meter-foot">
              <span>
                5G 频段 <b>{metrics.wifi.bands.fiveG}%</b>
              </span>
              <span>
                2.4G <b>{metrics.wifi.bands.twoFourG}%</b>
              </span>
            </footer>
          </article>

          <article className="ov-meter-card" data-testid="meter-card-temperature">
            <header className="ov-meter-head">
              <span className="ov-meter-icon icon-temp">
                <Thermometer size={16} />
              </span>
              <div>
                <h3>温度</h3>
                <p>客厅 · 含室外曲线</p>
              </div>
              <span className="ov-chip">舒适</span>
            </header>
            <div className="ov-meter-value">
              <strong>{metrics.temperature.current}</strong>
              <span>°C 室内</span>
              <em className="ov-value-side">室外 {metrics.temperature.outdoor}°C</em>
            </div>
            <div className="ov-chart-box">
              <SparklineChart
                values={metrics.temperature.series}
                secondary={metrics.temperature.outdoorSeries}
                color="#2f9e6a"
                secondaryColor="#8fa9d8"
                height={76}
                uid="temperature"
                unit="°C"
              />
              <div className="ov-chart-axis">
                <span>00:00</span>
                <span>12:00</span>
                <span>23:00</span>
              </div>
            </div>
            <footer className="ov-meter-foot">
              <span>
                最低 <b>{metrics.temperature.min}°C</b>
              </span>
              <span>
                最高 <b>{metrics.temperature.max}°C</b>
              </span>
            </footer>
          </article>

          <article className="ov-meter-card" data-testid="meter-card-humidity">
            <header className="ov-meter-head">
              <span className="ov-meter-icon icon-humidity">
                <Droplets size={16} />
              </span>
              <div>
                <h3>湿度</h3>
                <p>客厅 · 舒适区间 40–60%</p>
              </div>
              <span className="ov-chip">
                {metrics.humidity.current >= metrics.humidity.comfortLow && metrics.humidity.current <= metrics.humidity.comfortHigh
                  ? '适宜'
                  : metrics.humidity.current > metrics.humidity.comfortHigh
                    ? '偏湿'
                    : '偏干'}
              </span>
            </header>
            <div className="ov-meter-value">
              <strong>{metrics.humidity.current}</strong>
              <span>% 当前</span>
            </div>
            <div className="ov-chart-box">
              <SparklineChart
                values={metrics.humidity.series}
                color="#4f9bd8"
                height={76}
                uid="humidity"
                unit="%"
                band={[metrics.humidity.comfortLow, metrics.humidity.comfortHigh]}
              />
              <div className="ov-chart-axis">
                <span>00:00</span>
                <span>12:00</span>
                <span>23:00</span>
              </div>
            </div>
            <footer className="ov-meter-foot">
              <span>
                最低 <b>{metrics.humidity.min}%</b>
              </span>
              <span>
                最高 <b>{metrics.humidity.max}%</b>
              </span>
            </footer>
          </article>
        </div>

        <div className="ov-layout">
          <section className="panel ov-flow-card">
            <div className="panel-heading-inline">
              <div>
                <h3>今日能源分布</h3>
                <p className="muted">电表 / 水表与分项用电关系</p>
              </div>
              <span className="ov-updated">更新 {formatUpdatedAt(metrics.updatedAt)}</span>
            </div>
            <EnergyFlowChart
              water={metrics.water}
              electric={metrics.electric}
              distribution={metrics.distribution}
            />
            <div className="ov-flow-legend">
              <span>
                <i style={{ background: '#2f9e6a' }} /> 电表 <b>{metrics.electric.todayKwh} kWh</b>
              </span>
              <span>
                <i style={{ background: '#5b9cf5' }} /> 水表 <b>{metrics.water.todayM3} m³</b>
              </span>
              <span>
                <i style={{ background: '#e9b65e' }} /> 空调 <b>{metrics.distribution[0].value} kWh</b>
              </span>
            </div>
            <div className="ov-flow-summary">
              <div>
                <span>今日用水</span>
                <b>{metrics.water.todayM3} m³</b>
              </div>
              <div>
                <span>今日用电</span>
                <b>{metrics.electric.todayKwh} kWh</b>
              </div>
              <div>
                <span>预计电费</span>
                <b>¥{metrics.electric.cost}</b>
              </div>
              <div>
                <span>在线设备</span>
                <b>{metrics.wifi.connected} 台</b>
              </div>
            </div>
            <LensProgress
              value={onlineRate}
              label="设备在线率"
              valueLabel={`${onlineRate}% · ${onlineRate >= 100 ? '已完成' : '运行中'}`}
              testId="overview-progress"
            />
          </section>

          <section className="panel ov-table-card">
            <div className="panel-heading-inline">
              <div>
                <h3>房间环境</h3>
                <p className="muted">温度 / 湿度 / 光照 / 存在</p>
              </div>
              <Link to="/environment" className="link-button">
                详情
              </Link>
            </div>
            <div className="ov-table-wrap">
              <table className="ov-table" data-testid="overview-room-table">
                <thead>
                  <tr>
                    <th>房间</th>
                    <th>温度</th>
                    <th>湿度</th>
                    <th>光照</th>
                    <th>状态</th>
                  </tr>
                </thead>
                <tbody>
                  {metrics.rooms.map((room) => (
                    <tr key={room.roomId || room.name}>
                      <td className="ov-room-name">{room.name}</td>
                      <td>
                        <div className="ov-cell-meter">
                          <span>
                            <i
                              style={{
                                width: `${Math.max(6, Math.min(100, ((room.temperature ?? 0) / 40) * 100))}%`,
                                background: '#2f9e6a',
                              }}
                            />
                          </span>
                          <b>{room.temperature != null ? `${room.temperature}°` : '--'}</b>
                        </div>
                      </td>
                      <td>
                        <div className="ov-cell-meter">
                          <span>
                            <i
                              style={{
                                width: `${Math.max(6, Math.min(100, room.humidity ?? 0))}%`,
                                background: '#5b9cf5',
                              }}
                            />
                          </span>
                          <b>{room.humidity != null ? `${Math.round(room.humidity)}%` : '--'}</b>
                        </div>
                      </td>
                      <td>{room.illuminance != null ? `${Math.round(room.illuminance)} lx` : '--'}</td>
                      <td>
                        <span className={`ov-state-dot ${room.occupancy ? 'on' : ''}`} />
                        {room.occupancy ? '有人' : '无人'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel ov-table-card">
            <div className="panel-heading-inline">
              <div>
                <h3>设备功率</h3>
                <p className="muted">当前运行设备实时功率排行</p>
              </div>
              <Link to="/devices" className="link-button">
                设备中心
              </Link>
            </div>
            <div className="ov-table-wrap">
              <table className="ov-table" data-testid="overview-power-table">
                <thead>
                  <tr>
                    <th>设备</th>
                    <th>房间</th>
                    <th>功率</th>
                    <th>负载</th>
                  </tr>
                </thead>
                <tbody>
                  {metrics.powerRows.length === 0 && (
                    <tr>
                      <td colSpan={4} className="ov-table-empty">
                        暂无运行中设备
                      </td>
                    </tr>
                  )}
                  {metrics.powerRows.map((row) => (
                    <tr key={row.id || row.name}>
                      <td className="ov-room-name">{row.name}</td>
                      <td>{row.room}</td>
                      <td>
                        <b>{row.powerW >= 1000 ? `${(row.powerW / 1000).toFixed(2)} kW` : `${row.powerW} W`}</b>
                      </td>
                      <td>
                        <div className="ov-cell-meter">
                          <span>
                            <i
                              style={{
                                width: `${Math.max(8, Math.min(100, (row.powerW / 1200) * 100))}%`,
                                background: row.powerW > 600 ? '#e2b54e' : '#52bb83',
                              }}
                            />
                          </span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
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
          <AreaCard key={areaName} name={areaName} count={list.length}>
            <div className="dash-entity-grid">
              {list.map((entity) => (
                <EntityCard
                  key={entity.entityId}
                  entity={entity}
                  variant="tile"
                  busy={busyEntity === entity.entityId}
                  readOnly={!canControl}
                  onToggle={toggle}
                  onOpen={setMoreInfo}
                />
              ))}
            </div>
          </AreaCard>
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
            <p>水表、电表、WiFi、温度、湿度五项计量与能源图表，一屏掌握家庭运行状态。</p>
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

            <div className="layout-card-editor" data-testid="layout-cards-editor">
              <h4>实体卡片</h4>
              <p className="muted">
                勾选显示/隐藏实体卡片，使用上下箭头调整概览中的显示顺序；保存后立即生效。
              </p>
              <ul className="layout-card-list">
                {orderedDraftEntities.map((entity, index) => {
                  const visible = !draftLayout.cards.hidden.includes(entity.entityId);
                  return (
                    <li key={entity.entityId} data-testid={`layout-card-${entity.entityId}`}>
                      <label>
                        <input
                          type="checkbox"
                          checked={visible}
                          onChange={(event) =>
                            setDraftLayout((previous) =>
                              toggleCard(previous, entity.entityId, event.target.checked),
                            )
                          }
                          data-testid={`layout-card-visible-${entity.entityId}`}
                        />
                        <span>
                          <strong>{entity.name}</strong>
                          <small>{entity.entityId}</small>
                        </span>
                      </label>
                      <div className="heading-actions">
                        <button
                          className="btn-ghost"
                          disabled={index === 0}
                          onClick={() =>
                            setDraftLayout((previous) =>
                              moveCard(previous, entity.entityId, -1, allEntityIds),
                            )
                          }
                          aria-label="上移实体卡片"
                          data-testid={`layout-card-up-${entity.entityId}`}
                        >
                          <ArrowUp size={13} />
                        </button>
                        <button
                          className="btn-ghost"
                          disabled={index === orderedDraftEntities.length - 1}
                          onClick={() =>
                            setDraftLayout((previous) =>
                              moveCard(previous, entity.entityId, 1, allEntityIds),
                            )
                          }
                          aria-label="下移实体卡片"
                          data-testid={`layout-card-down-${entity.entityId}`}
                        >
                          <ArrowDown size={13} />
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          </section>
        )}

        {layout.sections
          .filter((section) => section.visible)
          .map((section) => (
            <React.Fragment key={section.id}>{blocks[section.id]}</React.Fragment>
          ))}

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
      </main>
    </div>
  );
}

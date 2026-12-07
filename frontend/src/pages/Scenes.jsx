import React, { useEffect, useMemo, useState } from 'react';
import {
  Clapperboard,
  Film,
  Home,
  LogOut,
  Moon,
  Play,
  Plus,
  RefreshCw,
  Sparkles,
  Sunrise,
  Thermometer,
  Trash2,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { formatTime } from '../api/client';
import { automationApi, envApi, sceneApi } from '../api/endpoints';
import { CAPABILITY_LABELS, TYPE_LABELS, formatCapabilityValue } from '../constants/labels';
import { useCatalogStore } from '../store/useCatalogStore';
import { useDeviceStore } from '../store/useDeviceStore';

const SCENE_ICONS = {
  home: Home,
  away: LogOut,
  sleep: Moon,
  movie: Film,
  morning: Sunrise,
};

/** 常见能力 → 值控件；场景动作只开放这些可直接表达的键。 */
const CAPABILITY_FIELDS = {
  power: { kind: 'bool', label: '开关' },
  brightness: { kind: 'number', min: 0, max: 100, step: 1, label: '亮度' },
  target_temp: { kind: 'number', min: 16, max: 30, step: 1, label: '目标温度' },
  opening: { kind: 'number', min: 0, max: 100, step: 1, label: '开合度' },
  volume: { kind: 'number', min: 0, max: 100, step: 1, label: '音量' },
  color_temp: { kind: 'number', min: 2700, max: 6500, step: 100, label: '色温' },
  fan_speed: { kind: 'enum', values: ['low', 'mid', 'high', 'auto'], label: '风速' },
};

const SENSORS = [
  { key: 'temperature', label: '温度', unit: '℃', min: 10, max: 40 },
  { key: 'humidity', label: '湿度', unit: '%', min: 0, max: 100 },
  { key: 'illuminance', label: '照度', unit: 'lx', min: 0, max: 2000 },
  { key: 'occupied', label: '有人', unit: '', min: 0, max: 1 },
];

const OPS = [
  { key: 'lt', label: '低于' },
  { key: 'gt', label: '高于' },
  { key: 'eq', label: '等于' },
];

function emptyAction(room, type) {
  return { room: room || '客厅', type: type || 'light', capability: 'power', value: true, delayS: 0 };
}

function emptyCondition() {
  return { sensor: 'temperature', op: 'lt', value: 26 };
}

function sensorMeta(key) {
  return SENSORS.find((item) => item.key === key) || SENSORS[0];
}

function conditionText(condition) {
  const clause = condition?.all?.[0];
  if (!clause) return '';
  const meta = sensorMeta(clause.sensor);
  const op = OPS.find((item) => item.key === clause.op)?.label || clause.op;
  if (clause.sensor === 'occupied') {
    return `仅当${Number(clause.value) > 0 ? '有人' : '无人'}时执行`;
  }
  return `仅当${meta.label} ${op} ${clause.value}${meta.unit} 时执行`;
}

function actionText(action) {
  const target = action.target || {};
  const room = target.room ? `${target.room} ` : '';
  const type = TYPE_LABELS[target.type] || target.type || '设备';
  const value = formatCapabilityValue(action.capability, action.value);
  const delay = action.delay_ms ? `（延时 ${Math.round(action.delay_ms / 1000)} 秒）` : '';
  return `${room}${type} · ${CAPABILITY_LABELS[action.capability] || action.capability} → ${value}${delay}`;
}

function metric(value, digits = 1) {
  if (value === null || value === undefined || value === '') return '--';
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(digits) : '--';
}

function rangeText(range) {
  if (!Array.isArray(range) || range.length < 2) return '--';
  return `${metric(range[0], 0)}–${metric(range[1], 0)}`;
}

export default function Scenes() {
  const [scenes, setScenes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeRunId, setActiveRunId] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [runningId, setRunningId] = useState(null);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    name: '观影模式',
    description: '',
    actions: [emptyAction()],
    useCondition: false,
    condition: emptyCondition(),
  });
  const [env, setEnv] = useState(null);
  const [comfort, setComfort] = useState(null);
  const [basisError, setBasisError] = useState('');

  const rooms = useCatalogStore((state) => state.rooms);
  const types = useCatalogStore((state) => state.types);
  const loadCatalog = useCatalogStore((state) => state.load);
  const roomNames = useMemo(
    () => (rooms.length ? rooms.map((room) => room.name) : ['客厅', '主卧', '书房', '厨房']),
    [rooms],
  );
  const typeKeys = useMemo(
    () => (types.length ? types.map((type) => type.key) : Object.keys(TYPE_LABELS)),
    [types],
  );

  const sceneEvents = useDeviceStore((state) => state.sceneEvents);
  const resetSceneEvents = useDeviceStore((state) => state.resetSceneEvents);

  const load = async () => {
    setLoading(true);
    try {
      setScenes(await sceneApi.list());
      setError('');
    } catch (err) {
      setError(err.detail || '场景加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    loadCatalog();
  }, [loadCatalog]);

  const updateAction = (index, patch) =>
    setForm((prev) => ({
      ...prev,
      actions: prev.actions.map((item, i) => (i === index ? { ...item, ...patch } : item)),
    }));

  const addAction = () =>
    setForm((prev) => ({
      ...prev,
      actions: [...prev.actions, emptyAction(prev.actions[0]?.room, prev.actions[0]?.type)],
    }));

  const removeAction = (index) =>
    setForm((prev) => ({
      ...prev,
      actions: prev.actions.filter((_, i) => i !== index),
    }));

  const changeCapability = (index, capability) => {
    const field = CAPABILITY_FIELDS[capability];
    let value = true;
    if (field.kind === 'number') value = Math.round((field.min + field.max) / 2);
    if (field.kind === 'enum') value = field.values[0];
    updateAction(index, { capability, value });
  };

  useEffect(() => {
    let cancelled = false;
    Promise.all([envApi.latest(), automationApi.settings()])
      .then(([latest, settings]) => {
        if (cancelled) return;
        setEnv(latest);
        setComfort(settings?.comfort || null);
        setBasisError('');
      })
      .catch((err) => {
        if (!cancelled) setBasisError(err?.detail || err?.message || '温控依据加载失败');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const run = async (scene) => {
    setRunningId(scene.id);
    setError('');
    resetSceneEvents();
    setRunDetail(null);
    try {
      const result = await sceneApi.run(scene.id);
      setActiveRunId(result.runId);
      // WebSocket gives live progress; polling is the reliability fallback
      // (e.g. the socket reconnected after the run already finished).
      for (let attempt = 0; attempt < 20; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 700));
        try {
          const detail = await sceneApi.runDetail(result.runId);
          setRunDetail(detail);
          if (detail.status !== 'running') break;
        } catch {
          /* keep polling */
        }
      }
      load();
    } catch (err) {
      setError(err.detail || '场景执行失败');
    } finally {
      setRunningId(null);
    }
  };

  const events = useMemo(
    () => sceneEvents.filter((event) => !activeRunId || event.runId === activeRunId),
    [sceneEvents, activeRunId],
  );
  const liveSteps = events.filter((event) => event.item).map((event) => event.item);
  const steps = liveSteps.length > 0 ? liveSteps : runDetail?.trace || [];
  const explainedSteps = (runDetail?.trace?.length ? runDetail.trace : steps).filter(
    (step) => step.explanation,
  );
  const finished =
    (runDetail && runDetail.status !== 'running') ||
    (events.length > 0 && ['ok', 'partial', 'failed'].includes(events[events.length - 1].status));

  const createScene = async (event) => {
    event.preventDefault();
    if (form.actions.length === 0) {
      setError('至少需要一个动作');
      return;
    }
    const actions = form.actions.map((action) => ({
      target: { room: action.room, type: action.type },
      capability: action.capability,
      value: action.value,
      delay_ms: Math.min(60, Math.max(0, Number(action.delayS) || 0)) * 1000,
    }));
    const condition = form.useCondition
      ? {
          all: [
            {
              sensor: form.condition.sensor,
              op: form.condition.op,
              value: Number(form.condition.value),
            },
          ],
        }
      : {};
    const targets = [
      ...new Set(actions.map((action) => `${action.target.room}${TYPE_LABELS[action.target.type] || action.target.type}`)),
    ];
    try {
      await sceneApi.create({
        key: `custom-${Date.now()}`,
        name: form.name,
        icon: 'sparkles',
        description: form.description.trim() || `自定义场景：${targets.join('、')}`,
        priority: 50,
        cooldown_s: 0,
        actions,
        condition,
      });
      setShowForm(false);
      setForm({
        name: '观影模式',
        description: '',
        actions: [emptyAction()],
        useCondition: false,
        condition: emptyCondition(),
      });
      load();
    } catch (err) {
      setError(err.detail || '创建场景失败');
    }
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>一键场景</h2>
            <p>场景由“条件 + 动作集”构成，执行过程通过 WebSocket 实时回传。</p>
          </div>
          <div className="heading-actions">
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
            <button className="btn-primary" onClick={() => setShowForm((value) => !value)}>
              <Plus size={14} /> 新增场景
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <section
          style={{
            marginBottom: 16,
            padding: 16,
            borderRadius: 16,
            border: '1px solid var(--sh-border)',
            background: 'var(--sh-panel)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 10 }}>
            <Thermometer size={16} />
            <h3 style={{ margin: 0, fontSize: '0.92rem' }}>温控依据</h3>
            <span className="muted" style={{ marginLeft: 'auto' }}>
              {env?.updatedAt ? `更新于 ${formatTime(env.updatedAt)}` : '等待环境数据…'}
            </span>
          </div>

          {basisError && (
            <div className="alert error compact" style={{ marginBottom: 10 }}>
              {basisError}
            </div>
          )}

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 20px', fontSize: '0.78rem' }}>
            <div>
              <span className="muted">室外温度</span>{' '}
              <strong>{metric(env?.outdoorTemp)} ℃</strong>
            </div>
            <div>
              <span className="muted">夏季舒适区间</span>{' '}
              <strong>{rangeText(comfort?.summer_range)} ℃</strong>
            </div>
            <div>
              <span className="muted">冬季舒适区间</span>{' '}
              <strong>{rangeText(comfort?.winter_range)} ℃</strong>
            </div>
            <div>
              <span className="muted">滞回带宽</span>{' '}
              <strong>{metric(comfort?.hysteresis, 1)} ℃</strong>
            </div>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>
            {(env?.rooms || []).map((room) => (
              <span key={room.roomId ?? room.roomName} className="sync-pill">
                {room.roomName} · {metric(room.temperature)}℃ / {metric(room.humidity, 0)}%
              </span>
            ))}
            {(!env?.rooms || env.rooms.length === 0) && (
              <span className="muted">暂无房间环境数据</span>
            )}
          </div>

          <div style={{ marginTop: 14 }}>
            <div className="prop-label">最近一次执行中的温控解释</div>
            {explainedSteps.length > 0 ? (
              <ul
                style={{
                  margin: '8px 0 0',
                  paddingLeft: 18,
                  fontSize: '0.74rem',
                  color: 'var(--sh-muted)',
                  lineHeight: 1.7,
                }}
              >
                {explainedSteps.map((step, index) => (
                  <li key={`${step.step}-${index}`}>
                    <strong style={{ color: 'var(--sh-text)' }}>{step.message}</strong>：
                    {step.explanation}
                  </li>
                ))}
              </ul>
            ) : (
              <div className="muted" style={{ marginTop: 8 }}>
                执行场景后，这里会显示策略层给出的判定说明。
              </div>
            )}
          </div>
        </section>

        {showForm && (
          <form
            className="scene-form"
            onSubmit={createScene}
            style={{
              display: 'grid',
              gap: 12,
              padding: 16,
              marginBottom: 16,
              borderRadius: 16,
              border: '1px solid var(--sh-border)',
              background: 'var(--sh-panel)',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
              <label style={{ minWidth: 180 }}>
                场景名称
                <input
                  value={form.name}
                  maxLength={30}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  required
                />
              </label>
              <label style={{ flex: 1, minWidth: 240 }}>
                描述（可选）
                <input
                  value={form.description}
                  maxLength={80}
                  placeholder="例如：一键拉窗帘、关灯、开电视"
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                />
              </label>
            </div>

            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <strong style={{ fontSize: '0.82rem' }}>动作集</strong>
                <span className="muted" style={{ fontSize: '0.72rem' }}>
                  按顺序执行，可设置相对延时
                </span>
                <button
                  type="button"
                  className="btn-ghost"
                  style={{ marginLeft: 'auto' }}
                  onClick={addAction}
                >
                  <Plus size={13} /> 添加动作
                </button>
              </div>

              <div style={{ display: 'grid', gap: 8 }}>
                {form.actions.map((action, index) => {
                  const field = CAPABILITY_FIELDS[action.capability] || CAPABILITY_FIELDS.power;
                  return (
                    <div
                      key={index}
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        gap: 8,
                        alignItems: 'flex-end',
                        padding: 10,
                        borderRadius: 12,
                        border: '1px solid var(--sh-border)',
                        background: 'rgba(255, 255, 255, 0.02)',
                      }}
                    >
                      <label style={{ minWidth: 110 }}>
                        房间
                        <select
                          value={action.room}
                          onChange={(event) => updateAction(index, { room: event.target.value })}
                        >
                          {roomNames.map((room) => (
                            <option key={room} value={room}>
                              {room}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label style={{ minWidth: 130 }}>
                        设备类型
                        <select
                          value={action.type}
                          onChange={(event) => updateAction(index, { type: event.target.value })}
                        >
                          {typeKeys.map((key) => (
                            <option key={key} value={key}>
                              {TYPE_LABELS[key] || key}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label style={{ minWidth: 120 }}>
                        能力
                        <select
                          value={action.capability}
                          onChange={(event) => changeCapability(index, event.target.value)}
                        >
                          {Object.entries(CAPABILITY_FIELDS).map(([key, item]) => (
                            <option key={key} value={key}>
                              {item.label}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label style={{ minWidth: 120 }}>
                        目标值
                        {field.kind === 'bool' ? (
                          <select
                            value={action.value ? 'on' : 'off'}
                            onChange={(event) =>
                              updateAction(index, { value: event.target.value === 'on' })
                            }
                          >
                            <option value="on">开启</option>
                            <option value="off">关闭</option>
                          </select>
                        ) : field.kind === 'enum' ? (
                          <select
                            value={action.value}
                            onChange={(event) => updateAction(index, { value: event.target.value })}
                          >
                            {field.values.map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <input
                            type="number"
                            min={field.min}
                            max={field.max}
                            step={field.step}
                            value={action.value}
                            onChange={(event) =>
                              updateAction(index, { value: Number(event.target.value) })
                            }
                          />
                        )}
                      </label>
                      <label style={{ minWidth: 90 }}>
                        延时（秒）
                        <input
                          type="number"
                          min="0"
                          max="60"
                          value={action.delayS}
                          onChange={(event) =>
                            updateAction(index, { delayS: Number(event.target.value) })
                          }
                        />
                      </label>
                      <button
                        type="button"
                        className="btn-ghost"
                        disabled={form.actions.length === 1}
                        style={{ color: '#fca5a5' }}
                        onClick={() => removeAction(index)}
                      >
                        <Trash2 size={13} /> 移除
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 130 }}>
                <input
                  type="checkbox"
                  checked={form.useCondition}
                  onChange={(event) => setForm({ ...form, useCondition: event.target.checked })}
                />
                条件执行
              </label>
              {form.useCondition && (
                <>
                  <label style={{ minWidth: 100 }}>
                    传感器
                    <select
                      value={form.condition.sensor}
                      onChange={(event) => {
                        const sensor = event.target.value;
                        setForm({
                          ...form,
                          condition: {
                            ...form.condition,
                            sensor,
                            value: sensor === 'occupied' ? 1 : form.condition.value,
                          },
                        });
                      }}
                    >
                      {SENSORS.map((sensor) => (
                        <option key={sensor.key} value={sensor.key}>
                          {sensor.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  {form.condition.sensor !== 'occupied' && (
                    <>
                      <label style={{ minWidth: 90 }}>
                        判断
                        <select
                          value={form.condition.op}
                          onChange={(event) =>
                            setForm({
                              ...form,
                              condition: { ...form.condition, op: event.target.value },
                            })
                          }
                        >
                          {OPS.map((op) => (
                            <option key={op.key} value={op.key}>
                              {op.label}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label style={{ minWidth: 110 }}>
                        阈值（{sensorMeta(form.condition.sensor).unit}）
                        <input
                          type="number"
                          value={form.condition.value}
                          onChange={(event) =>
                            setForm({
                              ...form,
                              condition: {
                                ...form.condition,
                                value: Number(event.target.value),
                              },
                            })
                          }
                        />
                      </label>
                    </>
                  )}
                </>
              )}
            </div>

            {form.useCondition && (
              <div className="muted" style={{ fontSize: '0.72rem' }}>
                预览：
                {conditionText({
                  all: [
                    {
                      sensor: form.condition.sensor,
                      op: form.condition.op,
                      value: Number(form.condition.value),
                    },
                  ],
                })}
                ；不满足时点击执行会被跳过并说明原因。
              </div>
            )}

            <div style={{ display: 'flex', gap: 8 }}>
              <button className="btn-primary" type="submit">
                保存场景
              </button>
              <button type="button" className="btn-ghost" onClick={() => setShowForm(false)}>
                取消
              </button>
            </div>
          </form>
        )}

        <div className="scene-layout">
          <div className="scene-grid">
            {loading && <div className="empty-state">加载中…</div>}
            {scenes.map((scene) => {
              const SceneIcon = SCENE_ICONS[scene.key] || Sparkles;
              return (
              <article key={scene.id} className={`scene-card ${scene.enabled ? '' : 'disabled'}`}>
                <header>
                  <span className="scene-icon">
                    <SceneIcon size={18} />
                  </span>
                  <div>
                    <h3>{scene.name}</h3>
                    <p>{scene.description}</p>
                  </div>
                </header>
                <ul className="scene-actions">
                  {scene.actions.slice(0, 4).map((action, index) => (
                    <li key={index}>{actionText(action)}</li>
                  ))}
                  {scene.actions.length > 4 && <li>… 共 {scene.actions.length} 个动作</li>}
                </ul>
                {conditionText(scene.condition) && (
                  <div className="muted" style={{ fontSize: '0.7rem', marginBottom: 8 }}>
                    {conditionText(scene.condition)}
                  </div>
                )}
                <footer>
                  <span className="muted">上次执行：{formatTime(scene.lastRunAt)}</span>
                  <button
                    className="btn-primary"
                    disabled={!scene.enabled || runningId === scene.id}
                    onClick={() => run(scene)}
                  >
                    {runningId === scene.id ? <RefreshCw size={14} className="spin" /> : <Play size={14} />}
                    执行
                  </button>
                </footer>
              </article>
              );
            })}
            {!loading && scenes.length === 0 && (
              <div className="empty-state">
                <Clapperboard size={28} />
                还没有场景
              </div>
            )}
          </div>

          <aside className="run-panel">
            <h3>执行进度</h3>
            {!activeRunId && <div className="muted">执行任意场景后，这里会实时显示每一步结果。</div>}
            {activeRunId && (
              <>
                <div className={`run-status ${finished ? 'done' : 'running'}`}>
                  {finished ? '执行完成' : '正在执行'} · Run #{activeRunId}
                </div>
                <ol className="run-steps">
                  {steps.map((item, index) => (
                    <li key={`${item.step}-${index}`} className={item.status}>
                      <span className="run-step-index">{item.step}</span>
                      <div>
                        <strong>{item.message}</strong>
                        {item.explanation && <p>{item.explanation}</p>}
                      </div>
                    </li>
                  ))}
                </ol>
                {events.filter((event) => !event.item).slice(-2).map((event, index) => (
                  <div key={index} className={`run-message ${event.status}`}>
                    {event.message || event.status}
                  </div>
                ))}
                {finished && runDetail && (
                  <div className={`run-message ${runDetail.status}`}>
                    {runDetail.status === 'ok'
                      ? '全部动作执行成功'
                      : runDetail.status === 'partial'
                        ? '部分动作失败，请查看步骤详情'
                        : '执行失败'}
                  </div>
                )}
              </>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}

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
  Trash2,
} from 'lucide-react';

import { formatTime } from '../api/client';
import { sceneApi } from '../api/endpoints';
import { CAPABILITY_LABELS, TYPE_LABELS, formatCapabilityValue } from '../constants/labels';
import { useDeviceStore } from '../store/useDeviceStore';

const SCENE_ICONS = {
  home: Home,
  away: LogOut,
  sleep: Moon,
  movie: Film,
  morning: Sunrise,
};

const SCENE_ROOMS = ['客厅', '主卧', '书房', '厨房'];

const ENUM_OPTIONS = {
  cool: '制冷',
  heat: '制热',
  fan: '送风',
  auto: '自动',
  dry: '除湿',
  low: '低',
  mid: '中',
  high: '高',
  hdmi1: 'HDMI 1',
  hdmi2: 'HDMI 2',
  cast: '投屏',
  start: '开始清扫',
  pause: '暂停',
  resume: '继续',
  dock: '回充',
};

const ACTION_CAPABILITIES = {
  ac: [
    { value: 'power', label: '开关', kind: 'bool', default: true },
    { value: 'target_temp', label: '目标温度', kind: 'int', min: 16, max: 30, step: 1, unit: '°C', default: 26 },
    { value: 'mode', label: '模式', kind: 'enum', options: ['cool', 'heat', 'fan', 'auto', 'dry'], default: 'cool' },
    { value: 'fan_speed', label: '风速', kind: 'enum', options: ['low', 'mid', 'high', 'auto'], default: 'auto' },
  ],
  light: [
    { value: 'power', label: '开关', kind: 'bool', default: true },
    { value: 'brightness', label: '亮度', kind: 'int', min: 0, max: 100, step: 1, unit: '%', default: 80 },
    { value: 'color_temp', label: '色温', kind: 'int', min: 2700, max: 6500, step: 100, unit: 'K', default: 4000 },
  ],
  curtain: [
    { value: 'opening', label: '开合度', kind: 'int', min: 0, max: 100, step: 1, unit: '%', default: 100 },
  ],
  dehumidifier: [
    { value: 'power', label: '开关', kind: 'bool', default: true },
    { value: 'target_humidity', label: '目标湿度', kind: 'int', min: 30, max: 70, step: 1, unit: '%', default: 55 },
    { value: 'fan_speed', label: '风速', kind: 'enum', options: ['low', 'mid', 'high', 'auto'], default: 'auto' },
  ],
  tv: [
    { value: 'power', label: '开关', kind: 'bool', default: true },
    { value: 'volume', label: '音量', kind: 'int', min: 0, max: 100, step: 1, unit: '%', default: 30 },
    { value: 'input', label: '信号源', kind: 'enum', options: ['hdmi1', 'hdmi2', 'cast'], default: 'hdmi1' },
  ],
  socket: [
    { value: 'power', label: '开关', kind: 'bool', default: true },
  ],
  vacuum: [
    { value: 'action', label: '动作', kind: 'enum', options: ['start', 'pause', 'resume', 'dock'], default: 'start' },
  ],
};

const SCENE_ACTION_TYPES = Object.keys(ACTION_CAPABILITIES);

function capabilityMeta(type, capability) {
  return (ACTION_CAPABILITIES[type] || ACTION_CAPABILITIES.light).find(
    (item) => item.value === capability,
  );
}

function createActionDraft(room = '客厅', type = 'light') {
  const first = ACTION_CAPABILITIES[type][0];
  return {
    room,
    type,
    capability: first.value,
    value: first.default,
  };
}

function actionDraftText(action) {
  const meta = capabilityMeta(action.type, action.capability);
  const typeLabel = TYPE_LABELS[action.type] || action.type;
  const room = action.room ? `${action.room}` : '';
  const valueText =
    meta?.kind === 'bool'
      ? action.value
        ? '打开'
        : '关闭'
      : formatCapabilityValue(action.capability, action.value);
  return `${room}${typeLabel}${valueText}`;
}

function actionText(action) {
  const target = action.target || {};
  const room = target.room ? `${target.room} ` : '';
  const type = TYPE_LABELS[target.type] || target.type || '设备';
  const value = formatCapabilityValue(action.capability, action.value);
  return `${room}${type} · ${CAPABILITY_LABELS[action.capability] || action.capability} → ${value}`;
}

export function ScenesPanel() {
  const [scenes, setScenes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeRunId, setActiveRunId] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [runningId, setRunningId] = useState(null);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    name: '观影模式',
    actions: [createActionDraft()],
  });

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
  const finished =
    (runDetail && runDetail.status !== 'running') ||
    (events.length > 0 && ['ok', 'partial', 'failed'].includes(events[events.length - 1].status));

  const toggleForm = () => {
    setShowForm((value) => {
      if (!value) {
        setForm({ name: '观影模式', actions: [createActionDraft()] });
      }
      return !value;
    });
  };

  const updateAction = (index, patch) => {
    setForm((previous) => ({
      ...previous,
      actions: previous.actions.map((action, actionIndex) =>
        actionIndex === index ? { ...action, ...patch } : action,
      ),
    }));
  };

  const changeActionType = (index, type) => {
    const first = ACTION_CAPABILITIES[type][0];
    updateAction(index, { type, capability: first.value, value: first.default });
  };

  const changeActionCapability = (index, capability) => {
    const action = form.actions[index];
    const meta = capabilityMeta(action.type, capability);
    updateAction(index, { capability, value: meta?.default ?? '' });
  };

  const addAction = () => {
    setForm((previous) => ({
      ...previous,
      actions: [...previous.actions, createActionDraft()],
    }));
  };

  const removeAction = (index) => {
    setForm((previous) => ({
      ...previous,
      actions: previous.actions.filter((_, actionIndex) => actionIndex !== index),
    }));
  };

  const createScene = async (event) => {
    event.preventDefault();
    try {
      const actions = form.actions.map((action) => {
        const meta = capabilityMeta(action.type, action.capability);
        let value = action.value;
        if (meta?.kind === 'int') value = Number(value);
        if (meta?.kind === 'bool') value = Boolean(value);
        return {
          target: { room: action.room, type: action.type },
          capability: action.capability,
          value,
        };
      });
      await sceneApi.create({
        key: `custom-${Date.now()}`,
        name: form.name.trim(),
        icon: 'sparkles',
        description: `自定义场景：${form.actions.map(actionDraftText).join('、')}`,
        priority: 50,
        cooldown_s: 0,
        actions,
      });
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.detail || '创建场景失败');
    }
  };

  return (
    <>
      <div className="linkage-panel-head">
        <div>
          <h3>一键场景</h3>
          <p className="muted">选择常用模式一键执行，执行过程实时回传。</p>
        </div>
        <div className="heading-actions">
          <button className="btn-ghost" onClick={load}>
            <RefreshCw size={14} /> 刷新
          </button>
          <button className="btn-primary" onClick={toggleForm}>
            <Plus size={14} /> 新增场景
          </button>
        </div>
      </div>

      {error && <div className="alert error">{error}</div>}

        {showForm && (
          <form className="scene-form" onSubmit={createScene} data-testid="scene-form">
            <div className="scene-form-head">
              <label>
                场景名称
                <input
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  data-testid="scene-name"
                  required
                />
              </label>
              <button
                className="btn-ghost"
                type="button"
                onClick={addAction}
                data-testid="scene-add-action"
              >
                <Plus size={14} /> 添加动作
              </button>
            </div>

            <div className="scene-action-list">
              {form.actions.map((action, index) => {
                const meta = capabilityMeta(action.type, action.capability);
                const capabilities = ACTION_CAPABILITIES[action.type] || [];
                return (
                  <div
                    className="scene-action-row"
                    key={index}
                    data-testid={`scene-action-${index}`}
                  >
                    <span className="scene-action-index">{index + 1}</span>
                    <label>
                      房间
                      <select
                        value={action.room}
                        onChange={(event) => updateAction(index, { room: event.target.value })}
                        data-testid={`scene-action-${index}-room`}
                      >
                        {SCENE_ROOMS.map((room) => (
                          <option key={room}>{room}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      设备
                      <select
                        value={action.type}
                        onChange={(event) => changeActionType(index, event.target.value)}
                        data-testid={`scene-action-${index}-type`}
                      >
                        {SCENE_ACTION_TYPES.map((type) => (
                          <option key={type} value={type}>
                            {TYPE_LABELS[type] || type}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      能力
                      <select
                        value={action.capability}
                        onChange={(event) => changeActionCapability(index, event.target.value)}
                        data-testid={`scene-action-${index}-capability`}
                      >
                        {capabilities.map((item) => (
                          <option key={item.value} value={item.value}>
                            {item.label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      值
                      {meta?.kind === 'bool' ? (
                        <select
                          value={action.value ? 'on' : 'off'}
                          onChange={(event) =>
                            updateAction(index, { value: event.target.value === 'on' })
                          }
                          data-testid={`scene-action-${index}-value`}
                        >
                          <option value="on">打开</option>
                          <option value="off">关闭</option>
                        </select>
                      ) : meta?.kind === 'enum' ? (
                        <select
                          value={action.value}
                          onChange={(event) => updateAction(index, { value: event.target.value })}
                          data-testid={`scene-action-${index}-value`}
                        >
                          {(meta.options || []).map((option) => (
                            <option key={option} value={option}>
                              {ENUM_OPTIONS[option] || option}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          type="number"
                          value={action.value}
                          min={meta?.min}
                          max={meta?.max}
                          step={meta?.step ?? 1}
                          onChange={(event) =>
                            updateAction(index, { value: event.target.value })
                          }
                          data-testid={`scene-action-${index}-value`}
                          required
                        />
                      )}
                    </label>
                    <button
                      className="btn-icon scene-action-remove"
                      type="button"
                      title="移除动作"
                      aria-label={`移除动作 ${index + 1}`}
                      onClick={() => removeAction(index)}
                      disabled={form.actions.length <= 1}
                      data-testid={`scene-action-${index}-remove`}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                );
              })}
            </div>

            <div className="scene-form-foot" data-testid="scene-form-foot">
              <span className="muted">共 {form.actions.length} 个动作，按顺序执行</span>
              <div className="heading-actions">
                <button className="btn-ghost" type="button" onClick={() => setShowForm(false)}>
                  取消
                </button>
                <button className="btn-primary" type="submit" data-testid="scene-submit">
                  保存场景
                </button>
              </div>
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
    </>
  );
}

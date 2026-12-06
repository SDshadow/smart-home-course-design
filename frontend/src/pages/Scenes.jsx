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
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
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

function actionText(action) {
  const target = action.target || {};
  const room = target.room ? `${target.room} ` : '';
  const type = TYPE_LABELS[target.type] || target.type || '设备';
  const value = formatCapabilityValue(action.capability, action.value);
  return `${room}${type} · ${CAPABILITY_LABELS[action.capability] || action.capability} → ${value}`;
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
    room: '客厅',
    type: 'light',
    enabled: true,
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

  const createScene = async (event) => {
    event.preventDefault();
    try {
      await sceneApi.create({
        key: `custom-${Date.now()}`,
        name: form.name,
        icon: 'sparkles',
        description: `自定义场景：${form.room}${TYPE_LABELS[form.type] || form.type}`,
        priority: 50,
        cooldown_s: 0,
        actions: [
          {
            target: { room: form.room, type: form.type },
            capability: 'power',
            value: form.enabled,
          },
        ],
      });
      setShowForm(false);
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

        {showForm && (
          <form className="inline-form" onSubmit={createScene}>
            <label>
              场景名称
              <input
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                required
              />
            </label>
            <label>
              房间
              <select
                value={form.room}
                onChange={(event) => setForm({ ...form, room: event.target.value })}
              >
                {['客厅', '主卧', '书房', '厨房'].map((room) => (
                  <option key={room}>{room}</option>
                ))}
              </select>
            </label>
            <label>
              设备
              <select
                value={form.type}
                onChange={(event) => setForm({ ...form, type: event.target.value })}
              >
                {Object.entries(TYPE_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              动作
              <select
                value={form.enabled ? 'on' : 'off'}
                onChange={(event) => setForm({ ...form, enabled: event.target.value === 'on' })}
              >
                <option value="on">打开</option>
                <option value="off">关闭</option>
              </select>
            </label>
            <button className="btn-primary" type="submit">
              保存场景
            </button>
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
      </main>
    </div>
  );
}

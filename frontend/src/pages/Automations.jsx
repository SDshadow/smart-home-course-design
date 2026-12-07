import React, { useEffect, useMemo, useState } from 'react';
import { Bolt, Clock, History, Pencil, Play, Plus, RefreshCw, Sparkles } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import AutomationEditor from '../components/automations/AutomationEditor';
import { automationV2Api, entityApi } from '../api/endpoints';
import { formatTime } from '../api/client';

function triggerText(trigger = {}) {
  if (trigger.platform === 'state') {
    return `${trigger.entity_id} 变为 ${trigger.to ?? '任意状态'}`;
  }
  if (trigger.platform === 'numeric_state') {
    const range = [
      trigger.above != null ? `高于 ${trigger.above}` : '',
      trigger.below != null ? `低于 ${trigger.below}` : '',
    ]
      .filter(Boolean)
      .join(' 且 ');
    return `${trigger.entity_id} ${range}${trigger.for ? `，持续 ${trigger.for} 秒` : ''}`;
  }
  if (trigger.platform === 'time') return `每天 ${trigger.at}`;
  return JSON.stringify(trigger);
}

function conditionText(condition = {}) {
  if (condition.condition === 'state') {
    return `${condition.entity_id} = ${condition.state ?? condition.to}`;
  }
  if (condition.condition === 'numeric_state') {
    return `${condition.entity_id} ${condition.above != null ? `> ${condition.above}` : ''}${
      condition.below != null ? ` < ${condition.below}` : ''
    }`;
  }
  if (condition.condition === 'time') {
    return `时间 ${condition.after || '--'} ~ ${condition.before || '--'}`;
  }
  if (condition.condition === 'and' || condition.condition === 'or') {
    return `${condition.condition.toUpperCase()} (${(condition.conditions || []).length} 项)`;
  }
  return condition.condition || '条件';
}

function actionText(action = {}) {
  if (action.delay !== undefined) {
    const seconds = typeof action.delay === 'object' ? action.delay.seconds : action.delay;
    return `等待 ${seconds} 秒`;
  }
  if (action.choose) return `条件分支（${action.choose.length} 个分支）`;
  if (action.repeat) {
    const count = typeof action.repeat === 'object' ? action.repeat.count : action.repeat;
    return `重复 ${count} 次`;
  }
  if (action.notification) {
    const message =
      typeof action.notification === 'object' ? action.notification.message : action.notification;
    return `通知：${message}`;
  }
  if (action.scene) return `执行场景：${action.scene}`;
  if (action.parallel) return `并行 ${action.parallel.length} 个分支`;
  const target = action.target?.entity_id;
  const entities = Array.isArray(target) ? target.join(' / ') : target || '未指定实体';
  return `${action.service} → ${entities}`;
}

function runStatusLabel(status) {
  if (status === 'running') return '运行中';
  if (status === 'ok') return '成功';
  if (status === 'partial') return '部分失败';
  if (status === 'failed') return '失败';
  return status || '未知';
}

function runStatusClass(status) {
  if (status === 'running') return 'running';
  if (status === 'partial') return 'partial';
  if (status === 'failed') return 'failed';
  return 'done';
}

function runAttempts(run) {
  const retries = (run.trace || []).filter(
    (step) => step.action === 'retry' && step.status === 'retrying',
  ).length;
  return retries + 1;
}

function runDuration(run) {
  if (!run.finishedAt) return '运行中';
  const started = new Date(run.startedAt).getTime();
  const finished = new Date(run.finishedAt).getTime();
  if (Number.isNaN(started) || Number.isNaN(finished)) return '--';
  return `${Math.max(0, (finished - started) / 1000).toFixed(1)}s`;
}

function traceText(step = {}) {
  if (step.action === 'delay') return `等待 ${step.seconds} 秒`;
  if (step.action === 'notification') return `通知：${step.message}`;
  if (step.action === 'scene') return `执行场景：${step.scene}`;
  if (step.action === 'variables') return `设置变量：${(step.keys || []).join(', ')}`;
  if (step.action === 'choose') return `条件分支：${step.message || step.status}`;
  if (step.action === 'repeat') return `重复 ${step.count} 次`;
  if (step.action === 'parallel') return `并行 ${step.branches} 个分支`;
  if (step.action === 'retry') return step.message || `第 ${step.attempt} 次重试`;
  return `${step.service ?? '服务'} → ${step.entityId || '--'}`;
}

export default function Automations() {
  const [automations, setAutomations] = useState([]);
  const [activeRunId, setActiveRunId] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [runningId, setRunningId] = useState(null);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [entities, setEntities] = useState([]);
  const [saving, setSaving] = useState(false);
  const [engineStatus, setEngineStatus] = useState(null);
  const [historyFor, setHistoryFor] = useState(null);
  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const [items, entityData, status] = await Promise.all([
        automationV2Api.list(),
        entityApi.list().catch(() => ({ items: [] })),
        automationV2Api.status().catch(() => null),
      ]);
      setAutomations(items);
      setEntities(Array.isArray(entityData) ? entityData : entityData?.items || []);
      setEngineStatus(status);
      setError('');
    } catch (err) {
      setError(err.detail || '自动化加载失败');
    }
  };

  const loadHistory = async (automation) => {
    setHistoryFor(automation);
    setHistoryLoading(true);
    setHistoryError('');
    try {
      setHistory(await automationV2Api.runs(automation.id));
    } catch (err) {
      setHistory([]);
      setHistoryError(err.detail || '运行历史加载失败');
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const run = async (automation) => {
    setRunningId(automation.id);
    setError('');
    setRunDetail(null);
    try {
      const result = await automationV2Api.run(automation.id);
      setActiveRunId(result.runId);
      setRunDetail({ id: result.runId, status: 'running', trace: [] });
      for (let attempt = 0; attempt < 20; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 600));
        try {
          const detail = await automationV2Api.runDetail(result.runId);
          setRunDetail(detail);
          if (detail.status !== 'running') break;
        } catch {
          /* keep polling */
        }
      }
      load();
      if (historyFor?.id === automation.id) {
        loadHistory(automation);
      }
    } catch (err) {
      setError(err.detail || '自动化执行失败');
    } finally {
      setRunningId(null);
    }
  };

  const selectRun = (run) => {
    setActiveRunId(run.id);
    setRunDetail(run);
  };

  const toggle = async (automation) => {
    try {
      const updated = await automationV2Api.update(automation.id, { enabled: !automation.enabled });
      setAutomations((items) => items.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setError(err.detail || '更新失败');
    }
  };

  const openCreate = () => {
    setEditing(null);
    setEditorOpen(true);
  };

  const openEdit = (automation) => {
    setEditing(automation);
    setEditorOpen(true);
  };

  const closeEditor = () => {
    setEditorOpen(false);
    setEditing(null);
  };

  const save = async (payload) => {
    setSaving(true);
    try {
      if (editing) {
        await automationV2Api.update(editing.id, payload);
      } else {
        await automationV2Api.create({ key: `custom-${Date.now()}`, ...payload });
      }
      closeEditor();
      await load();
    } finally {
      setSaving(false);
    }
  };

  const steps = useMemo(() => runDetail?.trace || [], [runDetail]);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>自动化</h2>
            <p>Home Assistant 风格 Trigger / Condition / Action，执行过程带 trace。</p>
          </div>
          <div className="heading-actions">
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
            <button className="btn-primary" onClick={openCreate}>
              <Plus size={14} /> 新增自动化
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        {editorOpen && (
          <AutomationEditor
            key={editing?.id || 'new'}
            initial={editing}
            entities={entities}
            onSubmit={save}
            onCancel={closeEditor}
            submitting={saving}
          />
        )}

        <div className="scene-layout">
          <div className="scene-grid">
            {automations.map((automation) => (
              <article key={automation.id} className={`scene-card ${automation.enabled ? '' : 'disabled'}`}>
                <header>
                  <span className="scene-icon">
                    <Bolt size={18} />
                  </span>
                  <div>
                    <h3>{automation.name}</h3>
                    <p>{automation.description || '未填写描述'}</p>
                  </div>
                </header>

                <div className="automation-trigger">
                  <Clock size={13} />
                  <span>{triggerText(automation.trigger)}</span>
                </div>

                <ul className="scene-actions">
                  {(automation.conditions || []).map((condition, index) => (
                    <li key={`c-${index}`}>条件：{conditionText(condition)}</li>
                  ))}
                  {(automation.actions || []).slice(0, 4).map((action, index) => (
                    <li key={`a-${index}`}>{actionText(action)}</li>
                  ))}
                  {(automation.actions || []).length > 4 && (
                    <li>… 共 {automation.actions.length} 个动作</li>
                  )}
                </ul>

                <footer>
                  <span className="muted">
                    上次触发：{formatTime(automation.lastTriggered)}
                  </span>
                  <div className="heading-actions">
                    <button className="btn-ghost" onClick={() => toggle(automation)}>
                      {automation.enabled ? '停用' : '启用'}
                    </button>
                    <button className="btn-ghost" onClick={() => openEdit(automation)}>
                      <Pencil size={13} /> 编辑
                    </button>
                    <button className="btn-ghost" onClick={() => loadHistory(automation)}>
                      <History size={13} /> 历史
                    </button>
                    <button
                      className="btn-primary"
                      disabled={!automation.enabled || runningId === automation.id}
                      onClick={() => run(automation)}
                    >
                      {runningId === automation.id ? (
                        <RefreshCw size={14} className="spin" />
                      ) : (
                        <Play size={14} />
                      )}
                      运行
                    </button>
                  </div>
                </footer>
              </article>
            ))}
            {automations.length === 0 && (
              <div className="empty-state">
                <Sparkles size={26} /> 还没有自动化
              </div>
            )}
          </div>

          <aside className="run-panel">
            <div className="panel-heading-inline">
              <h3>运行历史</h3>
              {historyFor && (
                <button className="btn-ghost" onClick={() => loadHistory(historyFor)}>
                  <RefreshCw size={12} /> 刷新
                </button>
              )}
            </div>
            {engineStatus?.retry && (
              <p className="run-retry-hint" data-testid="retry-policy">
                失败重试：
                {engineStatus.retry.enabled
                  ? `最多 ${engineStatus.retry.maxRetries} 次 · 线性退避 ${engineStatus.retry.delaySeconds}s`
                  : '已关闭'}
              </p>
            )}
            {!historyFor && (
              <div className="muted">点击自动化卡片上的「历史」查看运行记录。</div>
            )}
            {historyFor && (
              <p className="run-history-title">
                {historyFor.name}
                {historyLoading ? ' · 加载中…' : ''}
              </p>
            )}
            {historyError && <div className="alert error">{historyError}</div>}
            {historyFor && !historyLoading && history.length === 0 && !historyError && (
              <div className="muted">还没有运行记录。</div>
            )}
            {history.length > 0 && (
              <ul className="run-history">
                {history.map((run) => (
                  <li key={run.id}>
                    <button
                      type="button"
                      className={`run-history-item ${activeRunId === run.id ? 'active' : ''}`}
                      onClick={() => selectRun(run)}
                      data-testid={`run-history-${run.id}`}
                    >
                      <span className={`run-dot ${runStatusClass(run.status)}`} />
                      <span className="run-history-main">
                        <strong>Run #{run.id}</strong>
                        <small>
                          {formatTime(run.startedAt)} · {runDuration(run)} · {runAttempts(run)} 次尝试
                        </small>
                      </span>
                      <span className={`run-status-pill ${runStatusClass(run.status)}`}>
                        {runStatusLabel(run.status)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <h3>执行 Trace</h3>
            {!activeRunId && <div className="muted">运行任意自动化或选择历史记录后，这里会显示每一步动作。</div>}
            {activeRunId && (
              <>
                <div className={`run-status ${runStatusClass(runDetail?.status)}`}>
                  {runStatusLabel(runDetail?.status)} · Run #{activeRunId}
                </div>
                <ol className="run-steps">
                  {steps.map((step, index) => (
                    <li key={index} className={step.status}>
                      <span className="run-step-index">{step.step || index + 1}</span>
                      <div>
                        <strong>{traceText(step)}</strong>
                        {step.error && <p>{step.error}</p>}
                      </div>
                    </li>
                  ))}
                </ol>
                {steps.length === 0 && runDetail?.status === 'running' && (
                  <div className="muted">等待动作执行…</div>
                )}
              </>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}

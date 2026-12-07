import React, { useEffect, useMemo, useState } from 'react';
import { Bolt, Clock, Play, Plus, RefreshCw, Sparkles } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { automationV2Api } from '../api/endpoints';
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

export default function Automations() {
  const [automations, setAutomations] = useState([]);
  const [activeRunId, setActiveRunId] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [runningId, setRunningId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    name: '夜间关灯',
    description: '每天 23:00 关闭客厅主灯',
    trigger: '{"platform":"time","at":"23:00:00"}',
    conditions: '[]',
    actions: '[{"service":"turn_off","target":{"entity_id":"light.light_1"}}]',
  });

  const load = async () => {
    try {
      setAutomations(await automationV2Api.list());
      setError('');
    } catch (err) {
      setError(err.detail || '自动化加载失败');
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
    } catch (err) {
      setError(err.detail || '自动化执行失败');
    } finally {
      setRunningId(null);
    }
  };

  const toggle = async (automation) => {
    try {
      const updated = await automationV2Api.update(automation.id, { enabled: !automation.enabled });
      setAutomations((items) => items.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setError(err.detail || '更新失败');
    }
  };

  const create = async (event) => {
    event.preventDefault();
    try {
      await automationV2Api.create({
        key: `custom-${Date.now()}`,
        name: form.name,
        description: form.description,
        enabled: true,
        mode: 'single',
        trigger: JSON.parse(form.trigger),
        conditions: JSON.parse(form.conditions),
        actions: JSON.parse(form.actions),
      });
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.detail || err.message || '创建失败');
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
            <button className="btn-primary" onClick={() => setShowForm((value) => !value)}>
              <Plus size={14} /> 新增自动化
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        {showForm && (
          <form className="automation-form" onSubmit={create}>
            <label>
              名称
              <input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} required />
            </label>
            <label>
              描述
              <input
                value={form.description}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
              />
            </label>
            <label>
              Trigger JSON
              <textarea
                rows={4}
                value={form.trigger}
                onChange={(event) => setForm({ ...form, trigger: event.target.value })}
              />
            </label>
            <label>
              Conditions JSON
              <textarea
                rows={3}
                value={form.conditions}
                onChange={(event) => setForm({ ...form, conditions: event.target.value })}
              />
            </label>
            <label>
              Actions JSON
              <textarea
                rows={4}
                value={form.actions}
                onChange={(event) => setForm({ ...form, actions: event.target.value })}
              />
            </label>
            <button className="btn-primary" type="submit">
              保存自动化
            </button>
          </form>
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
            <h3>执行 Trace</h3>
            {!activeRunId && <div className="muted">运行任意自动化后，这里会显示每一步动作。</div>}
            {activeRunId && (
              <>
                <div className={`run-status ${runDetail?.status === 'running' ? 'running' : 'done'}`}>
                  {runDetail?.status === 'running' ? '正在执行' : '执行完成'} · Run #{activeRunId}
                </div>
                <ol className="run-steps">
                  {steps.map((step, index) => (
                    <li key={index} className={step.status}>
                      <span className="run-step-index">{step.step || index + 1}</span>
                      <div>
                        <strong>
                          {step.action === 'delay'
                            ? `等待 ${step.seconds} 秒`
                            : `${step.service} → ${step.entityId || '--'}`}
                        </strong>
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

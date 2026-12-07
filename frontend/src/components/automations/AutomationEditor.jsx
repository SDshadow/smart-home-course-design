import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, Braces, Plus, Trash2, Zap } from 'lucide-react';

import {
  ACTION_KINDS,
  CONDITION_KINDS,
  TRIGGER_PLATFORMS,
  advancedSectionsFromDraft,
  createAction,
  createCondition,
  createDraft,
  draftFromAutomation,
  draftFromSections,
  draftToPayload,
  validateDraft,
} from '../../utils/automationDraft';

const ENTITY_LIST_ID = 'automation-entity-options';

function Field({ label, children }) {
  return (
    <label className="automation-field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function EntityInput({ value, onChange, testId, placeholder = 'light.light_1' }) {
  return (
    <input
      list={ENTITY_LIST_ID}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={placeholder}
      data-testid={testId}
    />
  );
}

function IconButton({ label, onClick, children, testId }) {
  return (
    <button
      type="button"
      className="icon-btn"
      aria-label={label}
      title={label}
      onClick={onClick}
      data-testid={testId}
    >
      {children}
    </button>
  );
}

function TriggerFields({ trigger, patch }) {
  if (trigger.platform === 'time') {
    return (
      <Field label="触发时间">
        <input
          type="time"
          value={trigger.at}
          onChange={(event) => patch({ at: event.target.value })}
          data-testid="trigger-at"
        />
      </Field>
    );
  }
  if (trigger.platform === 'sun') {
    return (
      <>
        <Field label="日出 / 日落">
          <select value={trigger.event} onChange={(event) => patch({ event: event.target.value })}>
            <option value="sunrise">日出</option>
            <option value="sunset">日落</option>
          </select>
        </Field>
        <Field label="偏移（可选）">
          <input
            value={trigger.offset}
            onChange={(event) => patch({ offset: event.target.value })}
            placeholder="-00:30:00"
          />
        </Field>
      </>
    );
  }
  if (trigger.platform === 'mqtt') {
    return (
      <>
        <Field label="主题">
          <input
            value={trigger.topic}
            onChange={(event) => patch({ topic: event.target.value })}
            placeholder="esp32/doorbell"
            data-testid="trigger-topic"
          />
        </Field>
        <Field label="Payload（可选）">
          <input
            value={trigger.payload}
            onChange={(event) => patch({ payload: event.target.value })}
            placeholder="ON"
          />
        </Field>
      </>
    );
  }
  if (trigger.platform === 'webhook') {
    return (
      <Field label="Webhook ID">
        <input
          value={trigger.webhookId}
          onChange={(event) => patch({ webhookId: event.target.value })}
          placeholder="doorbell"
          data-testid="trigger-webhook-id"
        />
      </Field>
    );
  }

  const numericTrigger = trigger.platform === 'numeric_state';
  return (
    <>
      <Field label="实体 ID">
        <EntityInput
          value={trigger.entityId}
          onChange={(value) => patch({ entityId: value })}
          testId="trigger-entity"
        />
      </Field>
      {numericTrigger ? (
        <>
          <Field label="高于 (above)">
            <input
              type="number"
              step="any"
              value={trigger.above}
              onChange={(event) => patch({ above: event.target.value })}
              placeholder="30"
              data-testid="trigger-above"
            />
          </Field>
          <Field label="低于 (below)">
            <input
              type="number"
              step="any"
              value={trigger.below}
              onChange={(event) => patch({ below: event.target.value })}
              placeholder="10"
            />
          </Field>
        </>
      ) : (
        <>
          <Field label="从状态（可选）">
            <input
              value={trigger.from}
              onChange={(event) => patch({ from: event.target.value })}
              placeholder="off"
            />
          </Field>
          <Field label="到状态">
            <input
              value={trigger.to}
              onChange={(event) => patch({ to: event.target.value })}
              placeholder="on"
              data-testid="trigger-to"
            />
          </Field>
        </>
      )}
      <Field label="持续秒数（可选）">
        <input
          type="number"
          min="0"
          value={trigger.forSeconds}
          onChange={(event) => patch({ forSeconds: event.target.value })}
          placeholder="30"
        />
      </Field>
    </>
  );
}

function ConditionFields({ condition, index, update }) {
  return (
    <>
      <Field label="条件类型">
        <select
          value={condition.kind}
          onChange={(event) => update({ kind: event.target.value })}
          data-testid={`condition-kind-${index}`}
        >
          {CONDITION_KINDS.map((kind) => (
            <option key={kind.value} value={kind.value}>
              {kind.label}
            </option>
          ))}
        </select>
      </Field>
      {condition.kind === 'template' ? (
        <Field label="模板表达式">
          <input
            value={condition.template}
            onChange={(event) => update({ template: event.target.value })}
            placeholder="{{ is_state('light.light_1', 'on') }}"
            data-testid={`condition-template-${index}`}
          />
        </Field>
      ) : condition.kind === 'time' ? (
        <>
          <Field label="开始时间">
            <input
              type="time"
              value={condition.after}
              onChange={(event) => update({ after: event.target.value })}
              data-testid={`condition-after-${index}`}
            />
          </Field>
          <Field label="结束时间">
            <input
              type="time"
              value={condition.before}
              onChange={(event) => update({ before: event.target.value })}
            />
          </Field>
        </>
      ) : (
        <>
          <Field label="实体 ID">
            <EntityInput
              value={condition.entityId}
              onChange={(value) => update({ entityId: value })}
              testId={`condition-entity-${index}`}
            />
          </Field>
          {condition.kind === 'numeric_state' ? (
            <>
              <Field label="高于 (above)">
                <input
                  type="number"
                  step="any"
                  value={condition.above}
                  onChange={(event) => update({ above: event.target.value })}
                  data-testid={`condition-above-${index}`}
                />
              </Field>
              <Field label="低于 (below)">
                <input
                  type="number"
                  step="any"
                  value={condition.below}
                  onChange={(event) => update({ below: event.target.value })}
                />
              </Field>
            </>
          ) : (
            <Field label="目标状态">
              <input
                value={condition.state}
                onChange={(event) => update({ state: event.target.value })}
                placeholder="on"
                data-testid={`condition-state-${index}`}
              />
            </Field>
          )}
        </>
      )}
    </>
  );
}

function ActionFields({ action, index, update }) {
  return (
    <>
      <Field label="动作类型">
        <select
          value={action.kind}
          onChange={(event) => update({ kind: event.target.value })}
          data-testid={`action-kind-${index}`}
        >
          {ACTION_KINDS.map((kind) => (
            <option key={kind.value} value={kind.value}>
              {kind.label}
            </option>
          ))}
        </select>
      </Field>
      {action.kind === 'delay' && (
        <Field label="等待秒数">
          <input
            type="number"
            min="0"
            value={action.seconds}
            onChange={(event) => update({ seconds: event.target.value })}
            placeholder="5"
            data-testid={`action-seconds-${index}`}
          />
        </Field>
      )}
      {action.kind === 'notification' && (
        <>
          <Field label="通知标题（可选）">
            <input
              value={action.title}
              onChange={(event) => update({ title: event.target.value })}
              placeholder="自动化通知"
            />
          </Field>
          <Field label="通知内容">
            <input
              value={action.message}
              onChange={(event) => update({ message: event.target.value })}
              placeholder="客厅有人"
              data-testid={`action-message-${index}`}
            />
          </Field>
        </>
      )}
      {action.kind === 'scene' && (
        <Field label="场景 key">
          <input
            value={action.scene}
            onChange={(event) => update({ scene: event.target.value })}
            placeholder="night"
            data-testid={`action-scene-${index}`}
          />
        </Field>
      )}
      {action.kind === 'service' && (
        <>
          <Field label="服务">
            <input
              value={action.service}
              onChange={(event) => update({ service: event.target.value })}
              placeholder="turn_on"
              data-testid={`action-service-${index}`}
            />
          </Field>
          <Field label="目标实体（逗号分隔）">
            <EntityInput
              value={action.entityIds}
              onChange={(value) => update({ entityIds: value })}
              testId={`action-entities-${index}`}
              placeholder="light.light_1"
            />
          </Field>
          <Field label="服务数据（可选 JSON 对象）">
            <input
              value={action.data}
              onChange={(event) => update({ data: event.target.value })}
              placeholder='{"brightness": 128}'
              data-testid={`action-data-${index}`}
            />
          </Field>
        </>
      )}
    </>
  );
}

export default function AutomationEditor({ initial, entities = [], onSubmit, onCancel, submitting }) {
  const [draft, setDraft] = useState(() => (initial ? draftFromAutomation(initial) : createDraft()));
  const [errors, setErrors] = useState([]);

  const entityIds = useMemo(
    () =>
      (Array.isArray(entities) ? entities : [])
        .map((entity) => entity.entityId || entity.id)
        .filter(Boolean),
    [entities],
  );

  const patch = (updates) => setDraft((previous) => ({ ...previous, ...updates }));
  const patchTrigger = (updates) =>
    setDraft((previous) => ({ ...previous, trigger: { ...previous.trigger, ...updates } }));

  const updateCondition = (index, updates) =>
    setDraft((previous) => ({
      ...previous,
      conditions: previous.conditions.map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...updates } : item,
      ),
    }));

  const updateAction = (index, updates) =>
    setDraft((previous) => ({
      ...previous,
      actions: previous.actions.map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...updates } : item,
      ),
    }));

  const moveAction = (index, delta) =>
    setDraft((previous) => {
      const target = index + delta;
      if (target < 0 || target >= previous.actions.length) return previous;
      const actions = [...previous.actions];
      [actions[index], actions[target]] = [actions[target], actions[index]];
      return { ...previous, actions };
    });

  const toggleAdvanced = (enabled) => {
    setErrors([]);
    if (!enabled) {
      try {
        const sections = {
          trigger: JSON.parse(draft.advancedSections.trigger || '{}'),
          conditions: JSON.parse(draft.advancedSections.conditions || '[]'),
          actions: JSON.parse(draft.advancedSections.actions || '[]'),
        };
        setDraft(draftFromSections(draft, sections));
      } catch (error) {
        setErrors([error.message]);
      }
      return;
    }
    try {
      setDraft({
        ...draft,
        advanced: true,
        advancedSections: advancedSectionsFromDraft(draft),
      });
    } catch (error) {
      setErrors([`无法切换到高级模式：${error.message}`]);
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    const validation = validateDraft(draft);
    if (validation.length > 0) {
      setErrors(validation);
      return;
    }
    setErrors([]);
    try {
      await onSubmit(draftToPayload(draft));
    } catch (error) {
      setErrors([error.detail || error.message || '保存失败']);
    }
  };

  return (
    <form className="automation-editor" onSubmit={submit} data-testid="automation-editor">
      <header className="automation-editor-header">
        <div>
          <h3>
            <Zap size={16} /> {initial ? '编辑自动化' : '新增自动化'}
          </h3>
          <p>用表单组合触发器、条件与动作，无需手写整段 JSON。</p>
        </div>
        <label className="automation-advanced-toggle">
          <input
            type="checkbox"
            checked={draft.advanced}
            onChange={(event) => toggleAdvanced(event.target.checked)}
            data-testid="advanced-mode"
          />
          <Braces size={13} /> 高级 JSON 模式
        </label>
      </header>

      {errors.length > 0 && (
        <div className="alert error" data-testid="automation-errors">
          {errors.map((message) => (
            <div key={message}>{message}</div>
          ))}
        </div>
      )}

      <datalist id={ENTITY_LIST_ID}>
        {entityIds.map((entityId) => (
          <option key={entityId} value={entityId} />
        ))}
      </datalist>

      <section className="automation-editor-section">
        <h4>基本信息</h4>
        <div className="automation-editor-grid">
          <Field label="名称">
            <input
              value={draft.name}
              onChange={(event) => patch({ name: event.target.value })}
              placeholder="例如：夜间关灯"
              maxLength={64}
              data-testid="automation-name"
            />
          </Field>
          <Field label="描述">
            <input
              value={draft.description}
              onChange={(event) => patch({ description: event.target.value })}
              placeholder="每天 23:00 关闭客厅主灯"
              data-testid="automation-description"
            />
          </Field>
        </div>
      </section>

      {draft.advanced ? (
        <section className="automation-editor-section">
          <h4>高级 JSON</h4>
          <div className="automation-editor-grid single">
            <Field label="Trigger">
              <textarea
                rows={5}
                value={draft.advancedSections.trigger}
                onChange={(event) =>
                  patch({
                    advancedSections: { ...draft.advancedSections, trigger: event.target.value },
                  })
                }
                data-testid="advanced-trigger"
              />
            </Field>
            <Field label="Conditions">
              <textarea
                rows={4}
                value={draft.advancedSections.conditions}
                onChange={(event) =>
                  patch({
                    advancedSections: { ...draft.advancedSections, conditions: event.target.value },
                  })
                }
                data-testid="advanced-conditions"
              />
            </Field>
            <Field label="Actions">
              <textarea
                rows={5}
                value={draft.advancedSections.actions}
                onChange={(event) =>
                  patch({
                    advancedSections: { ...draft.advancedSections, actions: event.target.value },
                  })
                }
                data-testid="advanced-actions"
              />
            </Field>
          </div>
        </section>
      ) : (
        <>
          <section className="automation-editor-section">
            <h4>触发器</h4>
            <div className="automation-editor-grid">
              <Field label="触发方式">
                <select
                  value={draft.trigger.platform}
                  onChange={(event) => patchTrigger({ platform: event.target.value })}
                  data-testid="trigger-platform"
                >
                  {TRIGGER_PLATFORMS.map((platform) => (
                    <option key={platform.value} value={platform.value}>
                      {platform.label}
                    </option>
                  ))}
                </select>
              </Field>
              <TriggerFields trigger={draft.trigger} patch={patchTrigger} />
            </div>
          </section>

          <section className="automation-editor-section">
            <header className="automation-editor-section-head">
              <h4>条件（全部满足才执行）</h4>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => patch({ conditions: [...draft.conditions, createCondition()] })}
                data-testid="add-condition"
              >
                <Plus size={13} /> 添加条件
              </button>
            </header>
            {draft.conditions.length === 0 && (
              <p className="muted">没有条件，触发器命中后直接执行动作。</p>
            )}
            {draft.conditions.map((condition, index) => (
              <div className="automation-editor-card" key={index}>
                <div className="automation-editor-card-head">
                  <strong>条件 {index + 1}</strong>
                  <IconButton
                    label="删除条件"
                    testId={`remove-condition-${index}`}
                    onClick={() =>
                      patch({
                        conditions: draft.conditions.filter((_, itemIndex) => itemIndex !== index),
                      })
                    }
                  >
                    <Trash2 size={13} />
                  </IconButton>
                </div>
                <div className="automation-editor-grid">
                  <ConditionFields
                    condition={condition}
                    index={index}
                    update={(updates) => updateCondition(index, updates)}
                  />
                </div>
              </div>
            ))}
          </section>

          <section className="automation-editor-section">
            <header className="automation-editor-section-head">
              <h4>动作</h4>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => patch({ actions: [...draft.actions, createAction()] })}
                data-testid="add-action"
              >
                <Plus size={13} /> 添加动作
              </button>
            </header>
            {draft.actions.map((action, index) => (
              <div className="automation-editor-card" key={index}>
                <div className="automation-editor-card-head">
                  <strong>动作 {index + 1}</strong>
                  <div className="automation-editor-card-tools">
                    <IconButton
                      label="上移动作"
                      testId={`move-action-up-${index}`}
                      onClick={() => moveAction(index, -1)}
                    >
                      <ArrowUp size={13} />
                    </IconButton>
                    <IconButton
                      label="下移动作"
                      testId={`move-action-down-${index}`}
                      onClick={() => moveAction(index, 1)}
                    >
                      <ArrowDown size={13} />
                    </IconButton>
                    <IconButton
                      label="删除动作"
                      testId={`remove-action-${index}`}
                      onClick={() =>
                        patch({
                          actions: draft.actions.filter((_, itemIndex) => itemIndex !== index),
                        })
                      }
                    >
                      <Trash2 size={13} />
                    </IconButton>
                  </div>
                </div>
                <div className="automation-editor-grid">
                  <ActionFields
                    action={action}
                    index={index}
                    update={(updates) => updateAction(index, updates)}
                  />
                </div>
              </div>
            ))}
          </section>
        </>
      )}

      <footer className="automation-editor-footer">
        <button className="btn-primary" type="submit" disabled={submitting} data-testid="save-automation">
          {submitting ? '保存中…' : '保存自动化'}
        </button>
        <button className="btn-ghost" type="button" onClick={onCancel}>
          取消
        </button>
      </footer>
    </form>
  );
}

/**
 * Visual automation editor draft model.
 *
 * Keeps the form state separate from the HA-style engine JSON so the editor can
 * round-trip supported automations and fall back to raw JSON for advanced
 * action types (choose / repeat / parallel / variables).
 */

export const TRIGGER_PLATFORMS = [
  { value: 'state', label: '实体状态' },
  { value: 'numeric_state', label: '数值状态' },
  { value: 'time', label: '固定时间' },
  { value: 'sun', label: '日出 / 日落' },
  { value: 'mqtt', label: 'MQTT 消息' },
  { value: 'webhook', label: 'Webhook' },
];

export const CONDITION_KINDS = [
  { value: 'state', label: '实体状态' },
  { value: 'numeric_state', label: '数值范围' },
  { value: 'time', label: '时间窗口' },
  { value: 'template', label: '模板表达式' },
];

export const ACTION_KINDS = [
  { value: 'service', label: '调用服务' },
  { value: 'delay', label: '等待延时' },
  { value: 'notification', label: '发送通知' },
  { value: 'scene', label: '执行场景' },
];

const ACTION_BLOCKS = ['choose', 'repeat', 'parallel', 'variables'];

const EMPTY_TRIGGER = {
  platform: 'state',
  entityId: '',
  from: '',
  to: '',
  forSeconds: '',
  above: '',
  below: '',
  at: '23:00',
  event: 'sunrise',
  offset: '',
  topic: '',
  payload: '',
  webhookId: '',
};

function text(value) {
  if (value === undefined || value === null) return '';
  if (Array.isArray(value)) return value.join(', ');
  return String(value);
}

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function normalizeTime(value) {
  if (!value) return '';
  const parts = String(value).trim().split(':');
  if (parts.length >= 2) {
    return `${parts[0].padStart(2, '0')}:${parts[1].padStart(2, '0')}`;
  }
  return String(value).trim();
}

function timeForPayload(value) {
  const minutes = normalizeTime(value);
  return minutes ? `${minutes}:00` : '';
}

function listFromText(value) {
  return String(value || '')
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function numeric(value, label) {
  if (value === '' || value === undefined || value === null) return undefined;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) throw new Error(`${label}必须是数字`);
  return parsed;
}

function required(value, label) {
  const result = String(value ?? '').trim();
  if (!result) throw new Error(`请填写${label}`);
  return result;
}

function parseJson(value, fallback, label) {
  const source = String(value ?? '').trim();
  if (!source) return fallback;
  try {
    return JSON.parse(source);
  } catch {
    throw new Error(`${label} JSON 解析失败`);
  }
}

function supportsVisualAction(action) {
  if (!action || typeof action !== 'object' || Array.isArray(action)) return false;
  if (ACTION_BLOCKS.some((key) => key in action)) return false;
  return ['service', 'delay', 'notification', 'scene'].some((key) => key in action);
}

export function supportsVisualAutomation(automation) {
  const trigger = automation?.trigger;
  if (!trigger || !TRIGGER_PLATFORMS.some((item) => item.value === trigger.platform)) {
    return false;
  }
  const conditions = automation.conditions || [];
  if (!conditions.every((item) => CONDITION_KINDS.some((kind) => kind.value === item?.condition))) {
    return false;
  }
  return (automation.actions || []).every(supportsVisualAction);
}

export function createTrigger() {
  return { ...EMPTY_TRIGGER };
}

export function createCondition() {
  return {
    kind: 'state',
    entityId: '',
    state: '',
    above: '',
    below: '',
    after: '',
    before: '',
    template: '',
  };
}

export function createAction() {
  return {
    kind: 'service',
    service: 'turn_on',
    entityIds: '',
    data: '',
    seconds: '',
    message: '',
    title: '',
    scene: '',
  };
}

function createSections() {
  return { trigger: '{}', conditions: '[]', actions: '[]' };
}

export function createDraft() {
  return {
    name: '',
    description: '',
    trigger: createTrigger(),
    conditions: [],
    actions: [createAction()],
    advanced: false,
    advancedSections: createSections(),
  };
}

function conditionFromJson(condition) {
  const draft = createCondition();
  draft.kind = condition.condition;
  draft.entityId = text(condition.entity_id);
  draft.state = text(condition.state ?? condition.to);
  draft.above = text(condition.above);
  draft.below = text(condition.below);
  draft.after = normalizeTime(condition.after);
  draft.before = normalizeTime(condition.before);
  draft.template = text(condition.value ?? condition.template);
  return draft;
}

function actionFromJson(action) {
  const draft = createAction();
  if ('delay' in action) {
    const seconds = typeof action.delay === 'object' ? action.delay?.seconds : action.delay;
    draft.kind = 'delay';
    draft.seconds = text(seconds);
    return draft;
  }
  if ('notification' in action) {
    draft.kind = 'notification';
    if (typeof action.notification === 'object' && action.notification !== null) {
      draft.message = text(action.notification.message);
    } else {
      draft.message = text(action.notification);
    }
    draft.title = text(action.title);
    return draft;
  }
  if ('scene' in action) {
    draft.kind = 'scene';
    draft.scene = text(action.scene);
    return draft;
  }
  draft.kind = 'service';
  draft.service = text(action.service);
  draft.entityIds = text(action.target?.entity_id);
  draft.data = action.data && Object.keys(action.data).length ? pretty(action.data) : '';
  return draft;
}

export function draftFromAutomation(automation) {
  const draft = createDraft();
  draft.name = automation?.name || '';
  draft.description = automation?.description || '';
  if (!supportsVisualAutomation(automation)) {
    draft.advanced = true;
    draft.advancedSections = {
      trigger: pretty(automation?.trigger || {}),
      conditions: pretty(automation?.conditions || []),
      actions: pretty(automation?.actions || []),
    };
    return draft;
  }

  const trigger = automation.trigger || {};
  draft.trigger.platform = trigger.platform;
  draft.trigger.entityId = text(trigger.entity_id);
  draft.trigger.from = text(trigger.from);
  draft.trigger.to = text(trigger.to);
  draft.trigger.forSeconds = text(trigger.for);
  draft.trigger.above = text(trigger.above);
  draft.trigger.below = text(trigger.below);
  draft.trigger.at = normalizeTime(trigger.at);
  draft.trigger.event = trigger.event || 'sunrise';
  draft.trigger.offset = text(trigger.offset);
  draft.trigger.topic = text(trigger.topic);
  draft.trigger.payload = text(trigger.payload);
  draft.trigger.webhookId = text(trigger.webhook_id);
  draft.conditions = (automation.conditions || []).map(conditionFromJson);
  return { ...draft, actions: (automation.actions || []).map(actionFromJson) };
}

function buildTrigger(draftTrigger) {
  const platform = draftTrigger?.platform;
  if (!TRIGGER_PLATFORMS.some((item) => item.value === platform)) {
    throw new Error('请选择触发器类型');
  }
  const trigger = { platform };
  if (platform === 'time') {
    const at = timeForPayload(required(draftTrigger.at, '触发时间'));
    trigger.at = at;
    return trigger;
  }
  if (platform === 'sun') {
    trigger.event = draftTrigger.event === 'sunset' ? 'sunset' : 'sunrise';
    const offset = String(draftTrigger.offset || '').trim();
    if (offset) trigger.offset = offset;
    return trigger;
  }
  if (platform === 'mqtt') {
    trigger.topic = required(draftTrigger.topic, 'MQTT 主题');
    const payload = String(draftTrigger.payload || '').trim();
    if (payload) trigger.payload = payload;
    return trigger;
  }
  if (platform === 'webhook') {
    trigger.webhook_id = required(draftTrigger.webhookId, 'Webhook ID');
    return trigger;
  }

  trigger.entity_id = required(draftTrigger.entityId, '实体 ID');
  if (platform === 'numeric_state') {
    const above = numeric(draftTrigger.above, 'above 阈值');
    const below = numeric(draftTrigger.below, 'below 阈值');
    if (above === undefined && below === undefined) {
      throw new Error('数值触发器至少需要 above 或 below');
    }
    if (above !== undefined) trigger.above = above;
    if (below !== undefined) trigger.below = below;
  } else {
    const from = String(draftTrigger.from || '').trim();
    const to = String(draftTrigger.to || '').trim();
    if (from) trigger.from = from;
    if (to) trigger.to = to;
  }
  const forSeconds = numeric(draftTrigger.forSeconds, '持续秒数');
  if (forSeconds !== undefined) {
    if (forSeconds < 0) throw new Error('持续秒数不能为负数');
    trigger.for = forSeconds;
  }
  return trigger;
}

function buildCondition(draftCondition, index) {
  const prefix = `条件 ${index + 1}：`;
  const kind = draftCondition?.kind;
  if (!CONDITION_KINDS.some((item) => item.value === kind)) {
    throw new Error(`${prefix}请选择条件类型`);
  }
  const condition = { condition: kind };
  try {
    if (kind === 'template') {
      condition.value = required(draftCondition.template, '模板表达式');
      return condition;
    }
    if (kind === 'time') {
      const after = timeForPayload(draftCondition.after);
      const before = timeForPayload(draftCondition.before);
      if (after) condition.after = after;
      if (before) condition.before = before;
      if (!after && !before) throw new Error('请填写开始或结束时间');
      return condition;
    }
    condition.entity_id = required(draftCondition.entityId, '实体 ID');
    if (kind === 'numeric_state') {
      const above = numeric(draftCondition.above, 'above 阈值');
      const below = numeric(draftCondition.below, 'below 阈值');
      if (above === undefined && below === undefined) {
        throw new Error('数值条件至少需要 above 或 below');
      }
      if (above !== undefined) condition.above = above;
      if (below !== undefined) condition.below = below;
    } else {
      condition.state = required(draftCondition.state, '目标状态');
    }
    return condition;
  } catch (error) {
    throw new Error(`${prefix}${error.message}`);
  }
}

function buildAction(draftAction, index) {
  const prefix = `动作 ${index + 1}：`;
  const kind = draftAction?.kind;
  if (!ACTION_KINDS.some((item) => item.value === kind)) {
    throw new Error(`${prefix}请选择动作类型`);
  }
  try {
    if (kind === 'delay') {
      const seconds = numeric(draftAction.seconds, '等待秒数');
      if (seconds === undefined) throw new Error('请填写等待秒数');
      if (seconds < 0) throw new Error('等待秒数不能为负数');
      return { delay: seconds };
    }
    if (kind === 'notification') {
      const action = { notification: required(draftAction.message, '通知内容') };
      const title = String(draftAction.title || '').trim();
      if (title) action.title = title;
      return action;
    }
    if (kind === 'scene') {
      return { scene: required(draftAction.scene, '场景 key') };
    }
    const action = { service: required(draftAction.service, '服务名') };
    const entities = listFromText(draftAction.entityIds);
    if (entities.length === 0) throw new Error('请填写目标实体');
    action.target = { entity_id: entities.length === 1 ? entities[0] : entities };
    const data = parseJson(draftAction.data, undefined, '服务数据');
    if (data !== undefined) {
      if (typeof data !== 'object' || data === null || Array.isArray(data)) {
        throw new Error('服务数据必须是 JSON 对象');
      }
      if (Object.keys(data).length > 0) action.data = data;
    }
    return action;
  } catch (error) {
    throw new Error(`${prefix}${error.message}`);
  }
}

export function sectionsFromDraft(draft) {
  if (draft.advanced) {
    const trigger = parseJson(draft.advancedSections?.trigger, {}, '触发器');
    const conditions = parseJson(draft.advancedSections?.conditions, [], '条件');
    const actions = parseJson(draft.advancedSections?.actions, [], '动作');
    if (typeof trigger !== 'object' || trigger === null || Array.isArray(trigger)) {
      throw new Error('触发器必须是 JSON 对象');
    }
    if (!Array.isArray(conditions)) throw new Error('条件必须是 JSON 数组');
    if (!Array.isArray(actions)) throw new Error('动作必须是 JSON 数组');
    return { trigger, conditions, actions };
  }
  return {
    trigger: buildTrigger(draft.trigger),
    conditions: (draft.conditions || []).map(buildCondition),
    actions: (draft.actions || []).map(buildAction),
  };
}

export function validateDraft(draft) {
  const errors = [];
  if (!String(draft.name || '').trim()) errors.push('请填写自动化名称');
  else if (String(draft.name).trim().length > 64) errors.push('自动化名称不能超过 64 个字符');
  try {
    sectionsFromDraft(draft);
  } catch (error) {
    errors.push(error.message);
  }
  return errors;
}

export function draftToPayload(draft) {
  const sections = sectionsFromDraft(draft);
  return {
    name: String(draft.name || '').trim(),
    description: String(draft.description || '').trim(),
    ...sections,
  };
}

/** Serialize the current visual form into raw JSON for the advanced editor. */
export function advancedSectionsFromDraft(draft) {
  const attempt = (build, fallback) => {
    try {
      return build();
    } catch {
      return fallback;
    }
  };
  const trigger = attempt(() => buildTrigger(draft.trigger), {});
  const conditions = (draft.conditions || []).map((condition, index) =>
    attempt(() => buildCondition(condition, index), { condition: condition?.kind || 'state' }),
  );
  const actions = (draft.actions || []).map((action, index) =>
    attempt(() => buildAction(action, index), null),
  );
  return {
    trigger: pretty(trigger),
    conditions: pretty(conditions),
    actions: pretty(actions.filter(Boolean)),
  };
}

/** Rebuild visual fields from raw JSON when leaving advanced mode. */
export function draftFromSections(draft, sections) {
  const automation = { name: draft.name, description: draft.description, ...sections };
  if (!supportsVisualAutomation(automation)) {
    throw new Error('当前 JSON 包含可视化表单不支持的触发器、条件或动作，请保持在高级模式');
  }
  return { ...draftFromAutomation(automation), advanced: false, advancedSections: createSections() };
}

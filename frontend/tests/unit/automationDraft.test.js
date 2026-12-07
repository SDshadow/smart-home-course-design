import assert from 'node:assert/strict';
import test from 'node:test';

import {
  advancedSectionsFromDraft,
  createAction,
  createCondition,
  createDraft,
  createTrigger,
  draftFromAutomation,
  draftFromSections,
  draftToPayload,
  supportsVisualAutomation,
  validateDraft,
} from '../../src/utils/automationDraft.js';

function draftWith(overrides = {}) {
  return {
    ...createDraft(),
    name: '测试自动化',
    ...overrides,
  };
}

test('creates a state trigger and service action payload from the visual form', () => {
  const draft = draftWith({
    trigger: { ...createTrigger(), platform: 'state', entityId: 'light.light_1', to: 'on' },
    actions: [
      {
        ...createAction(),
        service: 'turn_on',
        entityIds: 'light.light_1, light.light_2',
        data: '{"brightness": 80}',
      },
    ],
  });

  assert.deepEqual(draftToPayload(draft), {
    name: '测试自动化',
    description: '',
    trigger: { platform: 'state', entity_id: 'light.light_1', to: 'on' },
    conditions: [],
    actions: [
      {
        service: 'turn_on',
        target: { entity_id: ['light.light_1', 'light.light_2'] },
        data: { brightness: 80 },
      },
    ],
  });
});

test('builds numeric triggers, time conditions and non-service actions', () => {
  const draft = draftWith({
    trigger: {
      ...createTrigger(),
      platform: 'numeric_state',
      entityId: 'sensor.ac_1_current_temp',
      above: '30',
      forSeconds: '30',
    },
    conditions: [
      {
        ...createCondition(),
        kind: 'time',
        after: '08:00',
        before: '22:00',
      },
    ],
    actions: [
      { ...createAction(), kind: 'delay', seconds: '5' },
      { ...createAction(), kind: 'notification', message: '温度过高', title: '提醒' },
      { ...createAction(), kind: 'scene', scene: 'night' },
    ],
  });

  assert.deepEqual(draftToPayload(draft), {
    name: '测试自动化',
    description: '',
    trigger: {
      platform: 'numeric_state',
      entity_id: 'sensor.ac_1_current_temp',
      above: 30,
      for: 30,
    },
    conditions: [{ condition: 'time', after: '08:00:00', before: '22:00:00' }],
    actions: [
      { delay: 5 },
      { notification: '温度过高', title: '提醒' },
      { scene: 'night' },
    ],
  });
});

test('round-trips supported automations without losing fields', () => {
  const automation = {
    name: '夜间关灯',
    description: '每天 23:00 关闭客厅主灯',
    trigger: { platform: 'time', at: '23:00:00' },
    conditions: [
      { condition: 'state', entity_id: 'binary_sensor.sensor_1_occupancy', state: 'on' },
      { condition: 'template', value: "{{ is_state('light.light_1', 'on') }}" },
    ],
    actions: [
      { service: 'turn_off', target: { entity_id: 'light.light_1' } },
      { notification: { message: '已关灯' }, title: '夜间' },
    ],
  };

  assert.equal(supportsVisualAutomation(automation), true);
  assert.deepEqual(draftToPayload(draftFromAutomation(automation)), {
    name: automation.name,
    description: automation.description,
    trigger: automation.trigger,
    conditions: automation.conditions,
    actions: [
      { service: 'turn_off', target: { entity_id: 'light.light_1' } },
      { notification: '已关灯', title: '夜间' },
    ],
  });
});

test('falls back to advanced JSON for choose/repeat actions', () => {
  const automation = {
    name: '高级自动化',
    description: '',
    trigger: { platform: 'webhook', webhook_id: 'doorbell' },
    conditions: [],
    actions: [{ choose: [{ conditions: [], sequence: [] }] }],
  };

  assert.equal(supportsVisualAutomation(automation), false);
  const draft = draftFromAutomation(automation);
  assert.equal(draft.advanced, true);
  assert.match(draft.advancedSections.actions, /"choose"/);

  const payload = draftToPayload(draft);
  assert.deepEqual(payload.trigger, automation.trigger);
  assert.deepEqual(payload.actions, automation.actions);
});

test('switching from visual to advanced mode serializes the current form', () => {
  const draft = draftWith({
    trigger: { ...createTrigger(), platform: 'time', at: '07:30' },
    actions: [{ ...createAction(), service: 'turn_on', entityIds: 'light.light_1' }],
  });

  const sections = advancedSectionsFromDraft(draft);
  const parsed = JSON.parse(sections.actions);
  assert.deepEqual(parsed, [
    { service: 'turn_on', target: { entity_id: 'light.light_1' } },
  ]);
  assert.deepEqual(JSON.parse(sections.trigger), {
    platform: 'time',
    at: '07:30:00',
  });

  const back = draftFromSections(
    { ...draft, advanced: true, advancedSections: sections },
    {
      trigger: JSON.parse(sections.trigger),
      conditions: [],
      actions: parsed,
    },
  );
  assert.equal(back.advanced, false);
  assert.equal(back.trigger.at, '07:30');
  assert.equal(back.actions[0].entityIds, 'light.light_1');
});

test('rejects advanced JSON that the visual form cannot represent', () => {
  assert.throws(
    () =>
      draftFromSections(draftWith(), {
        trigger: { platform: 'state', entity_id: 'light.light_1', to: 'on' },
        conditions: [],
        actions: [{ repeat: { count: 2, sequence: [] } }],
      }),
    /保持在高级模式/,
  );
});

test('validates required fields and malformed service data', () => {
  assert.deepEqual(validateDraft(createDraft()), [
    '请填写自动化名称',
    '请填写实体 ID',
  ]);

  const numericDraft = draftWith({
    trigger: { ...createTrigger(), platform: 'numeric_state', entityId: 'sensor.temp' },
  });
  assert.deepEqual(validateDraft(numericDraft), ['数值触发器至少需要 above 或 below']);

  const badDataDraft = draftWith({
    trigger: { ...createTrigger(), platform: 'time', at: '23:00' },
    actions: [
      { ...createAction(), service: 'turn_on', entityIds: 'light.light_1', data: '{bad json' },
    ],
  });
  assert.deepEqual(validateDraft(badDataDraft), ['动作 1：服务数据 JSON 解析失败']);
});

test('validates advanced JSON structure', () => {
  const draft = {
    ...draftWith(),
    advanced: true,
    advancedSections: {
      trigger: '{"platform":"time","at":"23:00:00"}',
      conditions: '[]',
      actions: '[{"choose": []}]',
    },
  };
  assert.deepEqual(validateDraft(draft), []);

  const broken = {
    ...draft,
    advancedSections: { ...draft.advancedSections, conditions: '{}' },
  };
  assert.deepEqual(validateDraft(broken), ['条件必须是 JSON 数组']);
});

export const DASHBOARD_SECTIONS = [
  { id: 'stats', label: '指标卡片', hint: '实体总数、运行中、温湿度与自动化数' },
  { id: 'scenes', label: '快捷场景', hint: '一键执行回家、离家、睡眠等场景' },
  { id: 'areas', label: '区域实体', hint: '按房间聚合的实体卡片与快捷开关' },
  { id: 'automations', label: '自动化摘要', hint: '启用状态与最近触发时间' },
];

const SECTION_IDS = DASHBOARD_SECTIONS.map((item) => item.id);

export function defaultLayout() {
  return {
    version: 1,
    sections: SECTION_IDS.map((id) => ({ id, visible: true })),
  };
}

export function sectionLabel(id) {
  return DASHBOARD_SECTIONS.find((item) => item.id === id)?.label || id;
}

export function normalizeLayout(data) {
  const order = [];
  const visibility = Object.fromEntries(SECTION_IDS.map((id) => [id, true]));
  const sections = Array.isArray(data?.sections) ? data.sections : [];
  for (const item of sections) {
    if (!item || typeof item !== 'object') continue;
    const id = item.id;
    if (!SECTION_IDS.includes(id) || order.includes(id)) continue;
    order.push(id);
    visibility[id] = item.visible !== false;
  }
  for (const id of SECTION_IDS) {
    if (!order.includes(id)) order.push(id);
  }
  return {
    version: 1,
    sections: order.map((id) => ({ id, visible: visibility[id] })),
  };
}

export function moveSection(layout, index, delta) {
  const target = index + delta;
  const sections = [...layout.sections];
  if (target < 0 || target >= sections.length) return layout;
  [sections[index], sections[target]] = [sections[target], sections[index]];
  return { ...layout, sections };
}

export function reorderSection(layout, fromIndex, toIndex) {
  const sections = [...layout.sections];
  if (
    fromIndex === toIndex ||
    fromIndex < 0 ||
    fromIndex >= sections.length ||
    toIndex < 0 ||
    toIndex >= sections.length
  ) {
    return layout;
  }
  const [moved] = sections.splice(fromIndex, 1);
  sections.splice(toIndex, 0, moved);
  return { ...layout, sections };
}

export function toggleSection(layout, id, visible) {
  return {
    ...layout,
    sections: layout.sections.map((item) =>
      item.id === id ? { ...item, visible } : item,
    ),
  };
}

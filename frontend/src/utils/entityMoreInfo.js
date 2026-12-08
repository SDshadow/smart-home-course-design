/** Formatting helpers shared by MoreInfo content and the entity detail page. */

export function formatAttribute(value) {
  if (Array.isArray(value)) return value.join('、');
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (value && typeof value === 'object') return JSON.stringify(value);
  return String(value ?? '--');
}

export function numericHistory(history) {
  return (history || [])
    .map((row) => Number(row.state))
    .filter((value) => !Number.isNaN(value));
}

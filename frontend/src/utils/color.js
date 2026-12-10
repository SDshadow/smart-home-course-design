/**
 * Map a user-selected furniture colour to the monochrome palette used by the
 * 2D editor. Keeps relative lightness so objects stay distinguishable.
 */
export function gradeColor(input) {
  if (typeof input !== 'string') return input;
  let hex = input.trim();
  if (/^#[0-9a-f]{3}$/i.test(hex)) {
    hex = `#${hex[1]}${hex[1]}${hex[2]}${hex[2]}${hex[3]}${hex[3]}`;
  }
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return input;
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  const luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const value = Math.max(28, Math.min(225, Math.round(luma * 0.92)));
  const channel = value.toString(16).padStart(2, '0');
  return `#${channel}${channel}${channel}`;
}

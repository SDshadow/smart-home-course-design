/**
 * Home Assistant inspired visual tokens shared by the new HA cards.
 *
 * The CSS variables live in smart.css; this module turns entity state into a
 * stable tone name and exposes density options so components/pages do not
 * duplicate boolean state checks or padding values.
 */

export const STATE_TONES = {
  active: 'active',
  inactive: 'inactive',
  unavailable: 'unavailable',
  unknown: 'unknown',
};

export const DENSITIES = {
  comfortable: { id: 'comfortable', label: '标准', cardGap: 10 },
  compact: { id: 'compact', label: '紧凑', cardGap: 8 },
};

export const DENSITY_OPTIONS = Object.values(DENSITIES);

const ACTIVE_CLIMATE_STATES = new Set(['cool', 'heat', 'dry', 'fan', 'heat_cool', 'auto']);

export function isEntityActive(entity) {
  const state = String(entity?.state ?? '').toLowerCase();
  if (!state || state === 'unknown' || state === 'unavailable') return false;
  if (entity?.domain === 'climate') return ACTIVE_CLIMATE_STATES.has(state);
  if (entity?.domain === 'cover') return state === 'open' || state === 'opening';
  if (entity?.domain === 'binary_sensor') return state === 'on';
  if (entity?.domain === 'media_player') return state === 'on' || state === 'playing';
  if (entity?.domain === 'vacuum') return state === 'cleaning' || state === 'returning';
  return state === 'on' || state === 'open';
}

export function entityTone(entity) {
  const state = String(entity?.state ?? '').toLowerCase();
  if (state === 'unavailable') return STATE_TONES.unavailable;
  if (!state || state === 'unknown') return STATE_TONES.unknown;
  return isEntityActive(entity) ? STATE_TONES.active : STATE_TONES.inactive;
}

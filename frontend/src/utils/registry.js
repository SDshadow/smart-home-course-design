/**
 * Adapt HA registry rows (/api/config/entities) + /api/states into the card
 * shape used by EntityCard/MoreInfoDialog.
 */

export function registryEntityToCard(entity, state, device) {
  return {
    id: entity.id,
    entityId: entity.entity_id,
    uniqueId: entity.unique_id,
    name: entity.name,
    domain: entity.domain,
    key: entity.key,
    state: state?.state ?? 'unknown',
    attributes: state?.attributes ?? {},
    unit: entity.unit_of_measurement ?? null,
    deviceClass: entity.device_class ?? null,
    available: entity.available !== false && state?.state !== 'unavailable',
    lastChanged: state?.last_changed ?? null,
    lastReported: state?.last_reported ?? null,
    device: device
      ? {
          id: Number(device.id),
          name: device.name,
          typeKey: device.type_key,
          areaId: device.area_id,
          areaName: device.area_name,
          online: device.online !== false,
        }
      : null,
  };
}

export function buildStateMap(states) {
  return new Map((states || []).map((state) => [state.entity_id, state]));
}

export function groupEntitiesByArea(entities, devices) {
  const deviceMap = new Map((devices || []).map((device) => [device.id, device]));
  const groups = new Map();
  for (const device of devices || []) {
    const key = device.area_id || 'unassigned';
    if (!groups.has(key)) groups.set(key, { devices: [], entities: [] });
    groups.get(key).devices.push(device);
  }
  for (const entity of entities || []) {
    const device = deviceMap.get(entity.device_id);
    const key = device?.area_id || 'unassigned';
    if (!groups.has(key)) groups.set(key, { devices: [], entities: [] });
    groups.get(key).entities.push(entity);
  }
  return groups;
}

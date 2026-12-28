import React from 'react';
import { Link } from 'react-router-dom';

import EntityIcon from '../entities/EntityIcon';
import { DOMAIN_LABELS, formatEntityState } from '../../constants/labels';
import { DENSITIES, entityTone, isEntityActive } from '../../constants/haTokens';

const CONTROL_DOMAINS = new Set([
  'light',
  'switch',
  'cover',
  'climate',
  'humidifier',
  'media_player',
]);

/** Compact one-line entity row, used by the entity list's row view. */
export default function EntityRow({
  entity,
  density = DENSITIES.comfortable.id,
  busy = false,
  readOnly = false,
  onToggle,
}) {
  const tone = entityTone(entity);
  const active = isEntityActive(entity);
  const canToggle = CONTROL_DOMAINS.has(entity.domain) && typeof onToggle === 'function';

  return (
    <div
      className="ha-entity-row"
      data-density={density}
      data-tone={tone}
      data-testid={`entity-row-${entity.entityId}`}
    >
      <Link
        to={entity.device?.id ? `/devices/${entity.device.id}` : '/devices'}
        className="ha-entity-row-main"
      >
        <span className={`entity-icon domain-${entity.domain}`}>
          <EntityIcon domain={entity.domain} size={16} />
        </span>
        <div className="ha-entity-row-copy">
          <strong>{entity.name}</strong>
          <span>{DOMAIN_LABELS[entity.domain] || entity.domain}</span>
        </div>
        <code className="ha-entity-row-id">{entity.entityId}</code>
        <span className={`entity-state tone-${tone}`}>
          {formatEntityState(entity.domain, entity.state, entity.unit)}
        </span>
      </Link>
      {canToggle && (
        <button
          className={`switch ${active ? 'on' : ''}`}
          disabled={busy || readOnly}
          title={readOnly ? '访客仅可查看' : undefined}
          onClick={() => onToggle(entity, active)}
          aria-pressed={active}
          aria-label={`${active ? '关闭' : '打开'} ${entity.name}`}
          data-testid={`entity-row-toggle-${entity.entityId}`}
        >
          <span className="switch-knob" />
        </button>
      )}
    </div>
  );
}

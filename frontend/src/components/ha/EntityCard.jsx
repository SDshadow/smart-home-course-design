import React from 'react';
import { Link } from 'react-router-dom';

import EntityIcon from '../entities/EntityIcon';
import { formatTime } from '../../api/client';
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

/**
 * Shared entity card used by Dashboard (variant="tile") and the entity list
 * (variant="grid"). Keeps the legacy class names so existing layout CSS and
 * Playwright gates keep working.
 */
export default function EntityCard({
  entity,
  variant = 'grid',
  density = DENSITIES.comfortable.id,
  busy = false,
  readOnly = false,
  onToggle,
  onOpen,
}) {
  const tone = entityTone(entity);
  const active = isEntityActive(entity);
  const canToggle = CONTROL_DOMAINS.has(entity.domain) && typeof onToggle === 'function';
  const stateText = formatEntityState(entity.domain, entity.state, entity.unit);
  const icon = (
    <span className={`entity-icon domain-${entity.domain}`}>
      <EntityIcon domain={entity.domain} size={variant === 'tile' ? 17 : 18} />
    </span>
  );
  const openLabel = `查看 ${entity.name} 详情`;

  if (variant === 'tile') {
    const main = (
      <>
        {icon}
        <div>
          <strong>{entity.name}</strong>
          <span>{stateText}</span>
        </div>
      </>
    );
    return (
      <div
        className={`dash-entity ha-entity-card ${active ? 'active' : ''}`}
        data-density={density}
        data-tone={tone}
        data-testid={`entity-card-${entity.entityId}`}
      >
        {onOpen ? (
          <button
            type="button"
            className="dash-entity-main ha-entity-link"
            onClick={() => onOpen(entity)}
            aria-label={openLabel}
          >
            {main}
          </button>
        ) : (
          <Link
            to={`/entities/${encodeURIComponent(entity.entityId)}`}
            className="dash-entity-main ha-entity-link"
          >
            {main}
          </Link>
        )}
        <span className={`ha-status-dot tone-${tone}`} aria-hidden="true" />
        {canToggle && (
          <button
            className={`switch ${active ? 'on' : ''}`}
            disabled={busy || readOnly}
            title={readOnly ? '访客仅可查看' : undefined}
            onClick={() => onToggle(entity, active)}
            aria-pressed={active}
            aria-label={`${active ? '关闭' : '打开'} ${entity.name}`}
            data-testid={`entity-toggle-${entity.entityId}`}
          >
            <span className="switch-knob" />
          </button>
        )}
      </div>
    );
  }

  const content = (
    <>
      {icon}
      <div className="entity-card-main">
        <div className="entity-card-head">
          <strong>{entity.name}</strong>
          <span className={`entity-state tone-${tone}`}>{stateText}</span>
        </div>
        <code>{entity.entityId}</code>
        <div className="entity-meta">
          <span>{DOMAIN_LABELS[entity.domain] || entity.domain}</span>
          {entity.device?.name && <span>{entity.device.name}</span>}
          {entity.lastChanged && <span>{formatTime(entity.lastChanged)}</span>}
        </div>
      </div>
    </>
  );

  if (onOpen) {
    return (
      <button
        type="button"
        className="entity-card ha-entity-card ha-entity-card-button"
        data-density={density}
        data-tone={tone}
        data-testid={`entity-card-${entity.entityId}`}
        onClick={() => onOpen(entity)}
        aria-label={openLabel}
      >
        {content}
      </button>
    );
  }

  return (
    <Link
      to={`/entities/${encodeURIComponent(entity.entityId)}`}
      className="entity-card ha-entity-card"
      data-density={density}
      data-tone={tone}
      data-testid={`entity-card-${entity.entityId}`}
    >
      {content}
    </Link>
  );
}

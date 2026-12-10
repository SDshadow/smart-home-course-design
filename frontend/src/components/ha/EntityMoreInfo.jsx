import React from 'react';

import EntityIcon from '../entities/EntityIcon';
import EntityControls from '../entities/EntityControls';
import Sparkline from '../devices/Sparkline';
import { formatTime } from '../../api/client';
import { ATTRIBUTE_LABELS, DOMAIN_LABELS, formatEntityState } from '../../constants/labels';
import { entityTone } from '../../constants/haTokens';
import { formatAttribute, numericHistory } from '../../utils/entityMoreInfo';

/** State icon/title block reused by the dialog and detail pages. */
export function MoreInfoIdentity({ detail }) {
  return (
    <>
      <span className={`entity-icon domain-${detail?.domain}`}>
        <EntityIcon domain={detail?.domain} size={22} />
      </span>
      <div className="ha-more-info-title">
        <h3 id="ha-more-info-title">{detail?.name || detail?.entityId}</h3>
        <code>{detail?.entityId}</code>
      </div>
    </>
  );
}

/** Current value + domain + last update. */
export function MoreInfoState({ detail }) {
  const tone = entityTone(detail);
  const stateText = detail
    ? formatEntityState(detail.domain, detail.state, detail.unit)
    : '';
  return (
    <div className="ha-more-info-state">
      <strong>{stateText}</strong>
      <span className={`entity-state tone-${tone}`}>
        {DOMAIN_LABELS[detail?.domain] || detail?.domain}
      </span>
      <span className="muted">更新于 {formatTime(detail?.lastChanged)}</span>
    </div>
  );
}

/** Quick action list, shared with EntityDetail. */
export function MoreInfoControls({ detail, busy = false, onCommand }) {
  if (!detail) return <div className="muted">暂无数据</div>;
  return (
    <>
      <EntityControls entity={detail} busy={busy} onCommand={onCommand} />
      {busy && <div className="muted">正在下发服务调用…</div>}
    </>
  );
}

/** Localized attribute grid, shared with EntityDetail. */
export function MoreInfoAttributes({ detail, exclude = [] }) {
  const attributes = Object.entries(detail?.attributes || {}).filter(
    ([key]) => !exclude.includes(key),
  );
  return (
    <dl className="ha-attribute-list" data-testid="more-info-attributes">
      {attributes.length === 0 && <dd className="muted">暂无属性</dd>}
      {attributes.map(([key, value]) => (
        <React.Fragment key={key}>
          <dt>{ATTRIBUTE_LABELS[key] || key}</dt>
          <dd>{formatAttribute(value)}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}

/** Numeric history sparkline with the shared empty-state copy. */
export function MoreInfoHistory({
  detail,
  history,
  loading = false,
  width = 420,
  height = 70,
}) {
  if (loading) return <div className="muted">加载中…</div>;
  const points = numericHistory(history);
  if (points.length < 2) {
    return (
      <div className="muted">
        该实体暂无足够的数值历史（状态型实体的变化记录在详情页历史列表）。
      </div>
    );
  }
  return (
    <Sparkline
      points={points}
      width={width}
      height={height}
      unit={detail?.unit || ''}
      color={entityTone(detail) === 'active' ? '#f5f5f5' : '#a3a3a3'}
    />
  );
}

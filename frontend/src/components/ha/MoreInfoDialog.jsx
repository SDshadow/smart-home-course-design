import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { X } from 'lucide-react';

import EntityIcon from '../entities/EntityIcon';
import EntityControls from '../entities/EntityControls';
import Sparkline from '../devices/Sparkline';
import { entityApi } from '../../api/endpoints';
import { formatTime } from '../../api/client';
import { ATTRIBUTE_LABELS, DOMAIN_LABELS, formatEntityState } from '../../constants/labels';
import { entityTone } from '../../constants/haTokens';

function formatAttribute(value) {
  if (Array.isArray(value)) return value.join('、');
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (value && typeof value === 'object') return JSON.stringify(value);
  return String(value ?? '--');
}

function numericHistory(history) {
  return (history || [])
    .map((row) => Number(row.state))
    .filter((value) => !Number.isNaN(value));
}

/**
 * HA-like MoreInfo dialog. Shows live state, attributes, history curve and the
 * existing entity quick controls without leaving the current page.
 */
export default function MoreInfoDialog({ entity, onClose, onUpdated }) {
  const entityId = entity?.entityId;
  const [detail, setDetail] = useState(entity);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setDetail(entity);
    setHistory([]);
    setError('');
    if (!entityId) return;

    let cancelled = false;
    setLoading(true);
    Promise.all([entityApi.get(entityId), entityApi.history(entityId, 100)])
      .then(([nextDetail, rows]) => {
        if (cancelled) return;
        setDetail(nextDetail);
        setHistory(rows);
      })
      .catch((err) => {
        if (!cancelled) setError(err.detail || '实体详情加载失败');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [entity, entityId]);

  useEffect(() => {
    if (!entityId) return undefined;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') onClose();
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [entityId, onClose]);

  const points = useMemo(() => numericHistory(history), [history]);
  const attributes = Object.entries(detail?.attributes || {});
  const tone = entityTone(detail);
  const stateText = detail
    ? formatEntityState(detail.domain, detail.state, detail.unit)
    : '';

  if (!entity) return null;

  const send = async (service, data = {}) => {
    setBusy(true);
    setError('');
    try {
      const result = await entityApi.command(entityId, service, data);
      setDetail((previous) => ({ ...previous, ...result.entity }));
      onUpdated?.(result.entity);
      const rows = await entityApi.history(entityId, 100);
      setHistory(rows);
    } catch (err) {
      setError(err.detail || '服务调用失败');
    } finally {
      setBusy(false);
    }
  };

  return createPortal(
    <div
      className="ha-more-info-overlay"
      data-testid="more-info-overlay"
      onClick={onClose}
    >
      <div
        className="ha-more-info"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ha-more-info-title"
        data-testid="more-info-dialog"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="ha-more-info-head">
          <span className={`entity-icon domain-${detail?.domain}`}>
            <EntityIcon domain={detail?.domain} size={22} />
          </span>
          <div className="ha-more-info-title">
            <h3 id="ha-more-info-title">{detail?.name || entityId}</h3>
            <code>{entityId}</code>
          </div>
          <button
            type="button"
            className="ha-more-info-close"
            onClick={onClose}
            aria-label="关闭详情"
            data-testid="more-info-close"
          >
            <X size={18} />
          </button>
        </header>

        <div className="ha-more-info-state">
          <strong>{stateText}</strong>
          <span className={`entity-state tone-${tone}`}>
            {DOMAIN_LABELS[detail?.domain] || detail?.domain}
          </span>
          <span className="muted">更新于 {formatTime(detail?.lastChanged)}</span>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="ha-more-info-grid">
          <section>
            <h4>快捷动作</h4>
            {loading && !detail?.attributes ? (
              <div className="muted">加载中…</div>
            ) : detail ? (
              <EntityControls entity={detail} busy={busy} onCommand={send} />
            ) : (
              <div className="muted">暂无数据</div>
            )}
          </section>

          <section>
            <h4>属性</h4>
            <dl className="ha-attribute-list" data-testid="more-info-attributes">
              {attributes.length === 0 && <dd className="muted">暂无属性</dd>}
              {attributes.map(([key, value]) => (
                <React.Fragment key={key}>
                  <dt>{ATTRIBUTE_LABELS[key] || key}</dt>
                  <dd>{formatAttribute(value)}</dd>
                </React.Fragment>
              ))}
            </dl>
          </section>
        </div>

        <section className="ha-more-info-history">
          <h4>历史曲线</h4>
          {loading ? (
            <div className="muted">加载中…</div>
          ) : points.length >= 2 ? (
            <Sparkline
              points={points}
              width={420}
              height={70}
              unit={detail?.unit || ''}
              color={tone === 'active' ? '#4ade80' : '#a78bfa'}
            />
          ) : (
            <div className="muted">该实体暂无足够的数值历史（状态型实体的变化记录在详情页历史列表）。</div>
          )}
        </section>

        <footer className="ha-more-info-foot">
          <Link to={`/entities/${encodeURIComponent(entityId)}`} className="link-button">
            打开完整详情
          </Link>
          <button type="button" className="btn-ghost" onClick={onClose}>
            关闭
          </button>
        </footer>
      </div>
    </div>,
    document.body,
  );
}

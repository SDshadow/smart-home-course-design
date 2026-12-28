import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';

import {
  MoreInfoAttributes,
  MoreInfoControls,
  MoreInfoHistory,
  MoreInfoIdentity,
  MoreInfoState,
} from './EntityMoreInfo';
import { entityApi } from '../../api/endpoints';

/**
 * HA-like MoreInfo dialog. Shows live state, attributes, history curve and the
 * existing entity quick controls without leaving the current page.
 */
export default function MoreInfoDialog({ entity, onClose, onUpdated, onService }) {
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
    if (!entityId) return undefined;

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
          <MoreInfoIdentity detail={{ ...detail, entityId }} />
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

        <MoreInfoState detail={detail} />

        {error && <div className="alert error">{error}</div>}

        <div className="ha-more-info-grid">
          <section>
            <h4>快捷动作</h4>
            {loading && !detail?.attributes ? (
              <div className="muted">加载中…</div>
            ) : (
              <MoreInfoControls detail={detail} busy={busy} onCommand={send} />
            )}
          </section>

          <section>
            <h4>属性</h4>
            <MoreInfoAttributes detail={detail} />
          </section>
        </div>

        <section className="ha-more-info-history">
          <h4>历史曲线</h4>
          <MoreInfoHistory detail={detail} history={history} loading={loading} />
        </section>

        <footer className="ha-more-info-foot">
          {onService && (
            <button
              type="button"
              className="btn-ghost"
              data-testid="more-info-service"
              onClick={() => onService({ ...detail, entityId })}
            >
              调用服务
            </button>
          )}
          <button type="button" className="btn-ghost" onClick={onClose}>
            关闭
          </button>
        </footer>
      </div>
    </div>,
    document.body,
  );
}

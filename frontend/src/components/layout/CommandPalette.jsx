import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import { Boxes, CornerDownLeft, Search } from 'lucide-react';

import { entityApi } from '../../api/endpoints';
import { DOMAIN_LABELS } from '../../constants/labels';
import { useAuthStore } from '../../store/useAuthStore';
import { can } from '../../utils/permissions';
import { APP_LINKS } from '../../constants/navigation';

/**
 * HA style command palette: Ctrl/Cmd+K searches Chinese page labels and
 * entities, Enter navigates to the page/entity detail.
 */
export default function CommandPalette() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [entities, setEntities] = useState([]);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState(0);
  const inputRef = useRef(null);

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setOpen((previous) => {
          if (!previous) {
            setQuery('');
            setActive(0);
          }
          return !previous;
        });
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    if (!open) return;
    if (inputRef.current) inputRef.current.focus();
    if (entities.length > 0 || loading) return;
    setLoading(true);
    entityApi
      .list()
      .then((data) => setEntities(data.items || []))
      .catch(() => setEntities([]))
      .finally(() => setLoading(false));
  }, [open, entities.length, loading]);

  const pages = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return APP_LINKS.filter((link) => !link.adminOnly || can(user, 'admin'))
      .filter((link) => !needle || link.label.toLowerCase().includes(needle))
      .map((link) => ({ kind: 'page', id: link.to, label: link.label, to: link.to }));
  }, [query, user]);

  const entityResults = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const matched = needle
      ? entities.filter(
          (entity) =>
            entity.name?.toLowerCase().includes(needle) ||
            entity.entityId?.toLowerCase().includes(needle) ||
            entity.device?.name?.toLowerCase().includes(needle),
        )
      : entities;
    return matched.slice(0, needle ? 10 : 6).map((entity) => ({
      kind: 'entity',
      id: entity.entityId,
      label: entity.name,
      hint: entity.entityId,
      domain: entity.domain,
      deviceId: entity.device?.id,
    }));
  }, [entities, query]);

  const results = useMemo(
    () => [...pages.map((page) => ({ ...page, hint: '页面' })), ...entityResults],
    [pages, entityResults],
  );

  useEffect(() => {
    setActive(0);
  }, [query]);

  useEffect(() => {
    if (!open) return undefined;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [open]);

  const close = () => setOpen(false);

  const choose = (item) => {
    if (!item) return;
    close();
    if (item.kind === 'page') navigate(item.to);
    else if (item.deviceId) navigate(`/devices/${item.deviceId}`);
    else navigate('/devices');
  };

  const onInputKeyDown = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
    } else if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive((index) => (results.length ? (index + 1) % results.length : 0));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((index) =>
        results.length ? (index - 1 + results.length) % results.length : 0,
      );
    } else if (event.key === 'Enter') {
      event.preventDefault();
      choose(results[active]);
    }
  };

  if (!open) return null;

  return createPortal(
    <div className="command-overlay" data-testid="command-overlay" onClick={close}>
      <div
        className="command-palette"
        role="dialog"
        aria-modal="true"
        aria-label="命令面板"
        data-testid="command-palette"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="command-search">
          <Search size={16} />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={onInputKeyDown}
            placeholder="搜索页面、设备或实体，回车跳转…"
            aria-label="搜索页面、设备或实体"
            data-testid="command-input"
          />
          <kbd>Esc</kbd>
        </div>

        <div className="command-results" data-testid="command-results">
          {results.length === 0 && (
            <div className="command-empty">{loading ? '加载中…' : '没有匹配的页面、设备或实体'}</div>
          )}
          {results.map((item, index) => (
            <button
              key={`${item.kind}-${item.id}`}
              type="button"
              className={`command-item ${index === active ? 'active' : ''}`}
              onMouseEnter={() => setActive(index)}
              onClick={() => choose(item)}
              data-testid={`command-item-${item.kind}-${item.id}`}
            >
              <span className="command-icon">
                {item.kind === 'page' ? <CornerDownLeft size={15} /> : <Boxes size={15} />}
              </span>
              <span className="command-copy">
                <strong>{item.label}</strong>
                <small>
                  {item.kind === 'entity'
                    ? `${item.hint} · ${DOMAIN_LABELS[item.domain] || item.domain}`
                    : item.hint}
                </small>
              </span>
              {index === active && <kbd>↵</kbd>}
            </button>
          ))}
        </div>

        <footer className="command-foot">
          <span>↑↓ 选择</span>
          <span>↵ 打开</span>
          <span>Esc 关闭</span>
        </footer>
      </div>
    </div>,
    document.body,
  );
}

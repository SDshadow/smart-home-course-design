import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { X, Wrench } from 'lucide-react';

import { serviceApi } from '../../api/endpoints';

function selectorKind(field) {
  const selector = field?.selector || {};
  if (selector.number) return 'number';
  if (selector.select) return 'select';
  if (selector.boolean) return 'boolean';
  return 'text';
}

function defaultValue(field) {
  if (field?.default !== undefined && field.default !== null) return field.default;
  return selectorKind(field) === 'boolean' ? false : '';
}

function parseIds(value) {
  return String(value || '')
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

/**
 * HA style service call dialog: pick domain/service, choose a target
 * (entity/device/area), render fields from the registry selector and show
 * pending/success/error feedback.
 */
export default function ServiceCallDialog({ entity, onClose, onSuccess }) {
  const [registry, setRegistry] = useState([]);
  const [domain, setDomain] = useState(entity?.domain || '');
  const [serviceName, setServiceName] = useState('');
  const [targetType, setTargetType] = useState('entity');
  const [targetId, setTargetId] = useState(entity?.entityId || '');
  const [values, setValues] = useState({});
  const [status, setStatus] = useState({ kind: 'idle', message: '' });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    serviceApi
      .list()
      .then((data) => {
        if (cancelled) return;
        setRegistry(data);
        const current = data.find((item) => item.domain === (entity?.domain || ''));
        const next = current || data[0];
        if (next) {
          setDomain(next.domain);
          setServiceName(Object.keys(next.services)[0] || '');
        }
      })
      .catch((err) => {
        if (!cancelled) setStatus({ kind: 'error', message: err.detail || '服务注册表加载失败' });
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [entity?.domain]);

  useEffect(() => {
    if (!entity) return undefined;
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
  }, [entity, onClose]);

  const domainConfig = useMemo(
    () => registry.find((item) => item.domain === domain),
    [registry, domain],
  );
  const service = domainConfig?.services?.[serviceName];
  const fields = service?.fields || {};

  useEffect(() => {
    const next = {};
    Object.entries(service?.fields || {}).forEach(([key, field]) => {
      next[key] = defaultValue(field);
    });
    setValues(next);
  }, [service]);

  if (!entity) return null;

  const switchDomain = (nextDomain) => {
    const config = registry.find((item) => item.domain === nextDomain);
    setDomain(nextDomain);
    setServiceName(config ? Object.keys(config.services)[0] || '' : '');
    setResult(null);
    setStatus({ kind: 'idle', message: '' });
  };

  const switchTargetType = (nextType) => {
    setTargetType(nextType);
    if (nextType === 'entity') setTargetId(entity.entityId || '');
    else if (nextType === 'device') setTargetId(String(entity.device?.id ?? ''));
    else setTargetId(String(entity.device?.areaId ?? ''));
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!service) return;
    const ids = parseIds(targetId);
    if (ids.length === 0) {
      setStatus({ kind: 'error', message: '请填写调用目标' });
      return;
    }
    const target = {
      entity: { entity_id: ids },
      device: { device_id: ids },
      area: { area_id: ids },
    }[targetType];

    const data = {};
    Object.entries(fields).forEach(([key, field]) => {
      const value = values[key];
      if (value === '' || value === undefined || value === null) return;
      data[key] = selectorKind(field) === 'number' ? Number(value) : value;
    });

    setStatus({ kind: 'pending', message: '正在执行服务调用…' });
    setResult(null);
    try {
      const response = await serviceApi.call(domain, serviceName, target, data);
      setResult(response);
      setStatus({
        kind: 'success',
        message: response.success
          ? `执行成功：已更新 ${response.changed?.length ?? 0} 个实体`
          : `执行完成：${response.results?.filter((item) => item.status === 'failed').length ?? 0} 个实体失败`,
      });
      onSuccess?.(response);
    } catch (err) {
      setStatus({ kind: 'error', message: err.detail || '服务调用失败' });
    }
  };

  return createPortal(
    <div className="ha-more-info-overlay" data-testid="service-call-overlay" onClick={onClose}>
      <form
        className="ha-more-info ha-service-call"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ha-service-call-title"
        data-testid="service-call-dialog"
        onClick={(event) => event.stopPropagation()}
        onSubmit={submit}
      >
        <header className="ha-more-info-head">
          <span className="entity-icon domain-switch">
            <Wrench size={20} />
          </span>
          <div className="ha-more-info-title">
            <h3 id="ha-service-call-title">调用服务</h3>
            <code>{entity.name} · {entity.entityId}</code>
          </div>
          <button
            type="button"
            className="ha-more-info-close"
            onClick={onClose}
            aria-label="关闭服务调用"
            data-testid="service-call-close"
          >
            <X size={18} />
          </button>
        </header>

        {loading ? (
          <div className="muted">服务注册表加载中…</div>
        ) : registry.length === 0 ? (
          <div className="alert info">当前没有可调用的服务。</div>
        ) : (
          <>
            <div className="ha-service-form">
              <label>
                领域
                <select
                  value={domain}
                  onChange={(event) => switchDomain(event.target.value)}
                  data-testid="service-domain"
                >
                  {registry.map((item) => (
                    <option key={item.domain} value={item.domain}>
                      {item.name}（{item.domain}）
                    </option>
                  ))}
                </select>
              </label>

              <label>
                服务
                <select
                  value={serviceName}
                  onChange={(event) => {
                    setServiceName(event.target.value);
                    setResult(null);
                    setStatus({ kind: 'idle', message: '' });
                  }}
                  data-testid="service-name"
                >
                  {Object.entries(domainConfig?.services || {}).map(([key, item]) => (
                    <option key={key} value={key}>
                      {item.name}（{key}）
                    </option>
                  ))}
                </select>
              </label>

              <label>
                目标类型
                <select
                  value={targetType}
                  onChange={(event) => switchTargetType(event.target.value)}
                  data-testid="service-target-type"
                >
                  <option value="entity">实体</option>
                  <option value="device">设备</option>
                  <option value="area">区域</option>
                </select>
              </label>

              <label className="ha-service-target">
                {targetType === 'entity' ? '实体 ID' : targetType === 'device' ? '设备 ID' : '区域 ID'}
                <input
                  value={targetId}
                  onChange={(event) => setTargetId(event.target.value)}
                  placeholder={
                    targetType === 'entity'
                      ? 'light.light_1'
                      : targetType === 'device'
                        ? '1'
                        : 'room_1'
                  }
                  data-testid="service-target"
                />
              </label>
            </div>

            <section className="ha-service-fields">
              <h4>服务参数</h4>
              {Object.keys(fields).length === 0 && (
                <div className="muted">该服务无需参数。</div>
              )}
              {Object.entries(fields).map(([key, field]) => {
                const kind = selectorKind(field);
                const schema = field.selector?.number || {};
                return (
                  <label key={key} className="ha-service-field">
                    <span>
                      {field.name || key}
                      {field.required && <em>*</em>}
                    </span>
                    {kind === 'select' ? (
                      <select
                        value={values[key] ?? ''}
                        onChange={(event) =>
                          setValues((previous) => ({ ...previous, [key]: event.target.value }))
                        }
                        data-testid={`service-field-${key}`}
                      >
                        {(field.selector?.select?.options || []).map((option) => (
                          <option key={option} value={option}>
                            {option}
                          </option>
                        ))}
                      </select>
                    ) : kind === 'boolean' ? (
                      <input
                        type="checkbox"
                        checked={Boolean(values[key])}
                        onChange={(event) =>
                          setValues((previous) => ({ ...previous, [key]: event.target.checked }))
                        }
                        data-testid={`service-field-${key}`}
                      />
                    ) : (
                      <input
                        type={kind === 'number' ? 'number' : 'text'}
                        value={values[key] ?? ''}
                        min={schema.min}
                        max={schema.max}
                        step={schema.step}
                        required={field.required}
                        onChange={(event) =>
                          setValues((previous) => ({ ...previous, [key]: event.target.value }))
                        }
                        data-testid={`service-field-${key}`}
                      />
                    )}
                    {schema.unit && <small>{schema.unit}</small>}
                  </label>
                );
              })}
            </section>

            {status.kind !== 'idle' && (
              <div
                className={`alert ${status.kind === 'error' ? 'error' : status.kind === 'success' ? 'success' : 'info'}`}
                data-testid="service-status"
                data-status={status.kind}
              >
                {status.message}
              </div>
            )}

            {result && (
              <ul className="ha-service-results" data-testid="service-results">
                {result.results?.map((item) => (
                  <li key={item.entityId}>
                    <span>{item.entityId}</span>
                    <strong className={item.status === 'ok' ? 'ok' : 'failed'}>
                      {item.status === 'ok' ? '成功' : item.error || '失败'}
                    </strong>
                  </li>
                ))}
              </ul>
            )}

            <footer className="ha-more-info-foot">
              <span className="muted">POST /api/services/{domain}/{serviceName}</span>
              <div className="heading-actions">
                <button type="button" className="btn-ghost" onClick={onClose}>
                  关闭
                </button>
                <button
                  type="submit"
                  className="btn-primary"
                  disabled={status.kind === 'pending'}
                  data-testid="service-submit"
                >
                  {status.kind === 'pending' ? '执行中…' : '执行服务'}
                </button>
              </div>
            </footer>
          </>
        )}
      </form>
    </div>,
    document.body,
  );
}

import React, { useEffect, useState } from 'react';

import { deviceApi } from '../../api/endpoints';
import { useDeviceStore } from '../../store/useDeviceStore';

const ENUM_LABELS = {
  cool: '制冷',
  heat: '制热',
  fan: '送风',
  auto: '自动',
  dry: '除湿',
  low: '低',
  mid: '中',
  high: '高',
  hdmi1: 'HDMI 1',
  hdmi2: 'HDMI 2',
  cast: '投屏',
  start: '开始清扫',
  pause: '暂停',
  resume: '继续',
  dock: '回充',
};

export default function CapabilityControl({ device, capability, schema }) {
  const value = device.state?.[capability];
  const [draft, setDraft] = useState(value);
  const [status, setStatus] = useState('');
  const [sending, setSending] = useState(false);

  useEffect(() => {
    setDraft(value);
  }, [value]);

  const send = async (nextValue) => {
    setSending(true);
    setStatus('');
    try {
      const result = await deviceApi.command(device.id, capability, nextValue);
      if (result.state) useDeviceStore.getState().applyState(device.id, result.state);
      setStatus(result.status === 'ok' ? 'success' : `failed:${result.error || result.status}`);
    } catch (error) {
      setStatus(`failed:${error.detail || '下发失败'}`);
    } finally {
      setSending(false);
    }
  };

  const label = schema.label || capability;

  if (schema.type === 'bool') {
    const on = Boolean(value);
    return (
      <div className="cap-row">
        <span className="cap-label">{label}</span>
        <button
          type="button"
          className={`switch ${on ? 'on' : ''}`}
          onClick={() => send(!on)}
          disabled={sending || !device.online}
          aria-pressed={on}
        >
          <span className="switch-knob" />
        </button>
        {status === 'success' && <span className="cap-ok">✓</span>}
        {status.startsWith('failed') && (
          <span className="cap-error" title={status.slice(7)}>
            失败
          </span>
        )}
      </div>
    );
  }

  if (schema.type === 'int' || schema.type === 'float') {
    const min = schema.min ?? 0;
    const max = schema.max ?? 100;
    const step = schema.type === 'float' ? 0.5 : 1;
    return (
      <div className="cap-block">
        <div className="cap-row">
          <span className="cap-label">
            {label}
            <span className="cap-unit"> {schema.unit || ''}</span>
          </span>
          <span className="cap-value">{draft ?? '--'}</span>
        </div>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={Number(draft ?? min)}
          disabled={sending || !device.online}
          onChange={(event) => setDraft(Number(event.target.value))}
          onPointerUp={() => send(Number(draft))}
          onKeyUp={(event) => {
            if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') send(Number(draft));
          }}
        />
        {status.startsWith('failed') && (
          <div className="cap-error-text">{status.slice(7)}</div>
        )}
      </div>
    );
  }

  if (schema.type === 'enum') {
    return (
      <div className="cap-row">
        <span className="cap-label">{label}</span>
        <select
          className="cap-select"
          value={value ?? ''}
          disabled={sending || !device.online}
          onChange={(event) => send(event.target.value)}
        >
          {(schema.values || []).map((option) => (
            <option key={option} value={option}>
              {ENUM_LABELS[option] || option}
            </option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <div className="cap-row">
      <span className="cap-label">{label}</span>
      <span className="cap-value">{String(value ?? '--')}</span>
    </div>
  );
}

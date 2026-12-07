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
};

function newRequestId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function errorMessage(error, fallback) {
  const detail = error?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail)) {
    const text = detail.map((item) => item?.msg).filter(Boolean).join('；');
    if (text) return text;
  }
  return error?.message || fallback;
}

function Feedback({ feedback }) {
  if (!feedback) return null;
  if (feedback.kind === 'error') {
    return <div className="cap-error-text">{feedback.text}</div>;
  }
  if (feedback.kind === 'success') {
    return <div className="cap-ok">✓ {feedback.text}</div>;
  }
  return (
    <div className="cap-unit" style={{ color: 'var(--sh-muted)' }}>
      ⏳ {feedback.text}
    </div>
  );
}

export default function CapabilityControl({ device, capability, schema }) {
  const value = device.state?.[capability];
  const [draft, setDraft] = useState(value);
  const [feedback, setFeedback] = useState(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    setDraft(value);
  }, [value]);

  const send = async (nextValue) => {
    setSending(true);
    setFeedback({ kind: 'sending', text: '下发中…' });
    try {
      const result = await deviceApi.command(device.id, capability, nextValue, newRequestId());
      if (result.state) useDeviceStore.getState().applyState(device.id, result.state);
      if (result.status === 'ok') {
        setFeedback({ kind: 'success', text: '已下发' });
      } else {
        setFeedback({
          kind: 'error',
          text:
            typeof result.error === 'string' && result.error
              ? result.error
              : `下发失败（${result.status || '未知状态'}）`,
        });
      }
    } catch (error) {
      setFeedback({ kind: 'error', text: errorMessage(error, '下发失败') });
    } finally {
      setSending(false);
    }
  };

  const label = schema.label || capability;
  const disabled = sending || !device.online;

  if (schema.type === 'bool') {
    const on = Boolean(value);
    return (
      <div className="cap-block">
        <div className="cap-row">
          <span className="cap-label">{label}</span>
          <button
            type="button"
            className={`switch ${on ? 'on' : ''}`}
            onClick={() => send(!on)}
            disabled={disabled}
            aria-pressed={on}
          >
            <span className="switch-knob" />
          </button>
        </div>
        <Feedback feedback={feedback} />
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
          disabled={disabled}
          onChange={(event) => setDraft(Number(event.target.value))}
          onPointerUp={() => send(Number(draft))}
          onKeyUp={(event) => {
            if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') send(Number(draft));
          }}
        />
        <Feedback feedback={feedback} />
      </div>
    );
  }

  if (schema.type === 'enum') {
    return (
      <div className="cap-block">
        <div className="cap-row">
          <span className="cap-label">{label}</span>
          <select
            className="cap-select"
            value={value ?? ''}
            disabled={disabled}
            onChange={(event) => send(event.target.value)}
          >
            {(schema.values || []).map((option) => (
              <option key={option} value={option}>
                {ENUM_LABELS[option] || option}
              </option>
            ))}
          </select>
        </div>
        <Feedback feedback={feedback} />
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

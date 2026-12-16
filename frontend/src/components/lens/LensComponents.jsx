import React from 'react';
import { Check } from 'lucide-react';

/**
 * React ports of the Lens component board (MIT, ruiqichenbiec/design-systems):
 * button, icon-button, switch, toggle-tile, choices, progress, drop wells.
 * Visual tokens and behaviours follow the base/glass kit in the showcase.
 */

export function LensButton({
  children,
  variant = 'glass',
  icon: Icon,
  className = '',
  ...props
}) {
  const tone = variant === 'primary' ? 'btn-primary' : 'btn-ghost';
  return (
    <button type="button" className={`lg-button lg-surface ${tone} ${className}`} {...props}>
      {Icon ? <Icon size={15} /> : null}
      {children}
    </button>
  );
}

export function LensIconButton({ children, className = '', ...props }) {
  return (
    <button type="button" className={`btn-icon lg-icon-button ${className}`} {...props}>
      {children}
    </button>
  );
}

export function LensSwitch({
  checked = false,
  disabled = false,
  compact = false,
  label,
  testId,
  className = '',
  ...props
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={Boolean(checked)}
      aria-label={label}
      disabled={disabled}
      data-testid={testId}
      className={`switch lg-switch ${compact ? 'compact' : ''} ${checked ? 'on' : ''} ${className}`}
      {...props}
    >
      <span className="switch-knob" />
    </button>
  );
}

export function LensToggleTile({
  icon: Icon,
  title,
  subtitle,
  active = false,
  className = '',
  ...props
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={Boolean(active)}
      className={`lg-toggle-tile lg-surface ${className}`}
      {...props}
    >
      {Icon ? <Icon size={24} /> : null}
      <span>
        <strong>{title}</strong>
        {subtitle ? <small>{subtitle}</small> : null}
      </span>
    </button>
  );
}

export function LensChoices({
  options = [],
  value,
  onChange,
  label,
  className = '',
  role = 'group',
}) {
  return (
    <div className={`lg-choices ${className}`} role={role} aria-label={label}>
      {options.map((option) => {
        const selected = option.value === value;
        const Icon = option.icon;
        return (
          <button
            key={option.value}
            type="button"
            className="lg-choice"
            aria-pressed={selected}
            disabled={option.disabled}
            data-testid={option.testId}
            onClick={() => onChange?.(option.value)}
          >
            {selected ? <Check size={14} /> : Icon ? <Icon size={14} /> : null}
            <span>{option.label}</span>
          </button>
        );
      })}
    </div>
  );
}

export function LensProgress({
  value = 0,
  label = '当前进度',
  valueLabel,
  className = '',
  testId,
}) {
  const percent = Math.max(0, Math.min(100, Number(value) || 0));
  const progress = percent / 100;
  const right = valueLabel ?? `${Math.round(percent)}% · ${percent >= 100 ? '已完成' : '进行中'}`;
  return (
    <div
      className={`lg-progress ${className}`}
      style={{ '--lg-progress': progress.toFixed(3) }}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      data-testid={testId}
    >
      <div className="lg-progress-heading">
        <span>{label}</span>
        <span className="lg-progress-value">{right}</span>
      </div>
      <div className="lg-progress-track">
        <span className="lg-progress-fill" />
        <span className="lg-progress-seal" />
      </div>
    </div>
  );
}

export function LensDropSelect({ options = [], value, onChange, label }) {
  return (
    <div className="lg-drop-choices" role="group" aria-label={label}>
      {options.map((option) => {
        const selected = option.value === value;
        const Icon = option.icon;
        return (
          <button
            key={option.value}
            type="button"
            className="lg-drop-option"
            aria-checked={selected}
            role="radio"
            onClick={() => onChange?.(option.value)}
          >
            <span className="lg-drop-well">
              {Icon ? <Icon size={24} /> : null}
            </span>
            <span className="lg-drop-caption">{option.label}</span>
          </button>
        );
      })}
    </div>
  );
}

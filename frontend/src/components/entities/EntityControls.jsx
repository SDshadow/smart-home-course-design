import React, { useEffect, useState } from 'react';

import { ENUM_LABELS, formatEntityState } from '../../constants/labels';

function ToggleRow({ label, checked, disabled, onChange }) {
  return (
    <div className="cap-row">
      <span className="cap-label">{label}</span>
      <button
        type="button"
        className={`switch ${checked ? 'on' : ''}`}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        aria-pressed={checked}
      >
        <span className="switch-knob" />
      </button>
    </div>
  );
}

function SliderRow({ label, value, min, max, step = 1, unit = '', disabled, onCommit }) {
  const [draft, setDraft] = useState(value);

  useEffect(() => {
    setDraft(value);
  }, [value]);

  return (
    <div className="cap-block">
      <div className="cap-row">
        <span className="cap-label">
          {label}
          {unit && <span className="cap-unit"> {unit}</span>}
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
        onPointerUp={() => onCommit(Number(draft))}
        onKeyUp={(event) => {
          if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') onCommit(Number(draft));
        }}
      />
    </div>
  );
}

function EnumRow({ label, value, options, disabled, onChange }) {
  return (
    <div className="cap-row">
      <span className="cap-label">{label}</span>
      <select className="cap-select" value={value ?? ''} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => (
          <option key={option} value={option}>
            {ENUM_LABELS[option] || option}
          </option>
        ))}
      </select>
    </div>
  );
}

export default function EntityControls({ entity, busy, onCommand }) {
  const disabled = busy || !entity.available;
  const attrs = entity.attributes || {};

  if (entity.domain === 'light') {
    const on = entity.state === 'on';
    return (
      <div className="cap-list">
        <ToggleRow label="开关" checked={on} disabled={disabled} onChange={(value) => onCommand(value ? 'turn_on' : 'turn_off')} />
        <SliderRow
          label="亮度"
          unit="%"
          value={attrs.brightness_pct ?? 0}
          min={0}
          max={100}
          disabled={disabled}
          onCommit={(value) => onCommand('set_brightness', { brightness_pct: value })}
        />
        <SliderRow
          label="色温"
          unit="K"
          value={attrs.color_temp_kelvin ?? 4000}
          min={2700}
          max={6500}
          step={100}
          disabled={disabled}
          onCommit={(value) => onCommand('set_color_temp', { color_temp_kelvin: value })}
        />
      </div>
    );
  }

  if (entity.domain === 'climate') {
    const on = entity.state !== 'off';
    return (
      <div className="cap-list">
        <ToggleRow label="空调开关" checked={on} disabled={disabled} onChange={(value) => onCommand(value ? 'turn_on' : 'turn_off')} />
        <SliderRow
          label="目标温度"
          unit="℃"
          value={attrs.temperature ?? 26}
          min={16}
          max={30}
          disabled={disabled}
          onCommit={(value) => onCommand('set_temperature', { temperature: value })}
        />
        <EnumRow
          label="模式"
          value={attrs.hvac_mode || 'cool'}
          options={['cool', 'heat', 'fan', 'dry', 'auto']}
          disabled={disabled}
          onChange={(value) => onCommand('set_hvac_mode', { hvac_mode: value })}
        />
        <EnumRow
          label="风速"
          value={attrs.fan_mode || 'auto'}
          options={['low', 'mid', 'high', 'auto']}
          disabled={disabled}
          onChange={(value) => onCommand('set_fan_mode', { fan_mode: value })}
        />
      </div>
    );
  }

  if (entity.domain === 'cover') {
    const position = attrs.current_position ?? 0;
    return (
      <div className="cap-list">
        <div className="entity-button-row">
          <button className="btn-ghost" disabled={disabled} onClick={() => onCommand('open_cover')}>
            打开
          </button>
          <button className="btn-ghost" disabled={disabled} onClick={() => onCommand('close_cover')}>
            关闭
          </button>
        </div>
        <SliderRow
          label="开合度"
          unit="%"
          value={position}
          min={0}
          max={100}
          disabled={disabled}
          onCommit={(value) => onCommand('set_cover_position', { position: value })}
        />
      </div>
    );
  }

  if (entity.domain === 'humidifier') {
    const on = entity.state === 'on';
    return (
      <div className="cap-list">
        <ToggleRow label="开关" checked={on} disabled={disabled} onChange={(value) => onCommand(value ? 'turn_on' : 'turn_off')} />
        <SliderRow
          label="目标湿度"
          unit="%"
          value={attrs.target_humidity ?? 55}
          min={30}
          max={70}
          disabled={disabled}
          onCommit={(value) => onCommand('set_humidity', { humidity: value })}
        />
      </div>
    );
  }

  if (entity.domain === 'media_player') {
    const on = entity.state === 'on';
    const volume = Math.round((attrs.volume_level ?? 0) * 100);
    return (
      <div className="cap-list">
        <ToggleRow label="电视开关" checked={on} disabled={disabled} onChange={(value) => onCommand(value ? 'turn_on' : 'turn_off')} />
        <SliderRow
          label="音量"
          unit="%"
          value={volume}
          min={0}
          max={100}
          disabled={disabled}
          onCommit={(value) => onCommand('volume_set', { volume_level: value / 100 })}
        />
        <EnumRow
          label="信号源"
          value={attrs.source || 'hdmi1'}
          options={attrs.source_list || ['hdmi1', 'hdmi2', 'cast']}
          disabled={disabled}
          onChange={(value) => onCommand('select_source', { source: value })}
        />
      </div>
    );
  }

  if (entity.domain === 'switch') {
    return (
      <div className="cap-list">
        <ToggleRow
          label="开关"
          checked={entity.state === 'on'}
          disabled={disabled}
          onChange={(value) => onCommand(value ? 'turn_on' : 'turn_off')}
        />
      </div>
    );
  }

  if (entity.domain === 'vacuum') {
    const status = entity.state || 'idle';
    const attrs = entity.attributes || {};
    return (
      <div className="cap-list">
        <div className="cap-row">
          <span className="cap-label">运行状态</span>
          <span className="cap-value">
            {attrs.status_label || formatEntityState('vacuum', status)}
          </span>
        </div>
        <div className="entity-button-row">
          <button
            className="btn-ghost"
            disabled={disabled || status === 'cleaning' || status === 'returning'}
            onClick={() => onCommand('start')}
          >
            开始清扫
          </button>
          <button
            className="btn-ghost"
            disabled={disabled || !(status === 'cleaning' || status === 'returning')}
            onClick={() => onCommand('pause')}
          >
            暂停
          </button>
          <button
            className="btn-ghost"
            disabled={disabled || status !== 'paused'}
            onClick={() => onCommand('resume')}
          >
            继续
          </button>
          <button
            className="btn-ghost"
            disabled={disabled || status === 'idle' || status === 'docked' || status === 'returning'}
            onClick={() => onCommand('dock')}
          >
            回充
          </button>
        </div>
      </div>
    );
  }

  return <div className="muted">该实体为只读传感器，没有可控服务。</div>;
}

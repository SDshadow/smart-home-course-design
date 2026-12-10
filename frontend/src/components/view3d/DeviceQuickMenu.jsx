import React, { useEffect, useMemo } from 'react';
import { Power, X } from 'lucide-react';

import CapabilityControl from '../devices/CapabilityControl';

const STATE_LABELS = {
  power: '开关',
  brightness: '亮度',
  color_temp: '色温',
  opening: '开合度',
  target_temp: '目标温度',
  fan_speed: '风速',
  mode: '模式',
  target_humidity: '目标湿度',
  current_humidity: '当前湿度',
  current_temp: '当前温度',
  humidity: '湿度',
  temperature: '温度',
  occupancy: '人体存在',
  illuminance: '光照',
  volume: '音量',
  input: '信号源',
};

export default function DeviceQuickMenu({ device, anchor, summary, busy, onClose, onTogglePower }) {
  const capabilities = useMemo(
    () =>
      Object.entries(device.capabilities || {}).filter(([, schema]) => schema.writable),
    [device.capabilities],
  );
  const readonly = useMemo(
    () =>
      Object.entries(device.state || {}).filter(
        ([key, value]) => key !== 'status' && value !== null && value !== undefined,
      ),
    [device.state],
  );

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <>
      <div className="device-quick-overlay" data-testid="device-quick-overlay" onClick={onClose} />
      <section
        className="device-quick-menu"
        data-testid="device-quick-menu"
        style={{ '--menu-x': `${anchor.x}px`, '--menu-y': `${anchor.y}px` }}
        onClick={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h3>{device.name}</h3>
            <p>
              {device.typeName || device.typeKey} · {device.roomName || '未分配'} ·{' '}
              {device.online === false ? '离线' : '在线'}
            </p>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onClose}
            data-testid="device-quick-close"
            aria-label="关闭快捷菜单"
          >
            <X size={15} />
          </button>
        </header>

        <div className="device-quick-state">
          <span className={`device-quick-dot ${device.online === false ? 'off' : 'on'}`} />
          {summary}
        </div>

        {device.capabilities?.power?.writable && (
          <button
            type="button"
            className={`btn-primary device-quick-power ${device.state?.power ? 'on' : ''}`}
            onClick={() => onTogglePower(device)}
            disabled={busy}
            data-testid="device-quick-power"
          >
            <Power size={14} />
            {busy ? '执行中…' : device.state?.power ? '关闭设备' : '打开设备'}
          </button>
        )}

        {capabilities.length > 0 ? (
          <div className="device-quick-controls">
            {capabilities.map(([capability, schema]) => (
              <CapabilityControl
                key={capability}
                device={device}
                capability={capability}
                schema={schema}
              />
            ))}
          </div>
        ) : (
          <dl className="device-quick-readonly">
            {readonly.map(([key, value]) => (
              <div key={key}>
                <dt>{STATE_LABELS[key] || key}</dt>
                <dd>{String(value)}</dd>
              </div>
            ))}
          </dl>
        )}

        <p className="device-quick-hint">点击空白处或按 Esc 关闭 · 仅控制设备，不修改布局</p>
      </section>
    </>
  );
}

import React from 'react';

import { useDeviceStore } from '../../store/useDeviceStore';

function summarize(device) {
  const state = device.state || {};
  switch (device.typeKey) {
    case 'ac':
      return state.power ? `${state.target_temp ?? '--'}℃` : '关';
    case 'light':
      return state.power ? `${state.brightness ?? '--'}%` : '关';
    case 'curtain':
      return `${state.opening ?? 0}%`;
    case 'dehumidifier':
      return state.power ? `${state.current_humidity ?? '--'}%` : '关';
    default:
      return state.power ? '开' : '关';
  }
}

export default function DeviceBadge2D({ obj }) {
  const device = useDeviceStore((state) => state.byObjectId[obj.id]);
  if (!device) return null;

  const state = device.state || {};
  const active = Boolean(state.power) || Number(state.opening) > 0;
  const color = !device.online ? '#ef4444' : active ? '#22c55e' : '#64748b';
  const width = obj.width || 100;
  const height = obj.height || 100;
  const rotation = obj.rotation || 0;
  const x = obj.x || 0;
  const y = obj.y || 0;
  const type = device.typeKey;

  return (
    <>
      <div
        className="device-ring"
        style={{
          left: `${x}px`,
          top: `${y}px`,
          width: `${width + 8}px`,
          height: `${height + 8}px`,
          transform: `translate(-50%, -50%) rotate(${rotation}deg)`,
          borderColor: active ? 'rgba(34,197,94,0.85)' : 'rgba(100,116,139,0.55)',
          boxShadow: active ? '0 0 18px rgba(34,197,94,0.35)' : 'none',
          opacity: device.online ? 1 : 0.5,
        }}
      />
      <div
        className={`device-pill ${device.online ? '' : 'offline'}`}
        style={{
          left: `${x}px`,
          top: `${y - height / 2 - 12}px`,
          borderColor: `${color}88`,
        }}
        title={`${device.name}${device.online ? '' : '（离线）'}`}
      >
        <span className="device-pill-dot" style={{ background: color }} />
        <span>{summarize(device)}</span>
        {type === 'ac' && state.power && (
          <span className="device-pill-sub">{state.current_temp ?? '--'}℃</span>
        )}
        {type === 'curtain' && <span className="device-pill-sub">帘</span>}
        {!device.online && <span className="device-pill-sub">离线</span>}
      </div>
    </>
  );
}

import React, { useMemo } from 'react';

const NON_OBSTACLE_SUBTYPES = new Set(['light', 'socket', 'sensor', 'curtain', 'floor']);
const FALLBACK_WALL_THICKNESS = 10;

function rectOf(obj) {
  return {
    w: Number(obj.width) || 0,
    h: Number(obj.height) || 0,
    x: Number(obj.x) || 0,
    y: Number(obj.y) || 0,
    rotation: Number(obj.rotation) || 0,
  };
}

function corners(rect) {
  const rad = (rect.rotation * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const hw = rect.w / 2;
  const hh = rect.h / 2;
  return [
    [-hw, -hh],
    [hw, -hh],
    [hw, hh],
    [-hw, hh],
  ].map(([lx, ly]) => [rect.x + lx * cos - ly * sin, rect.y + lx * sin + ly * cos]);
}

function computeBounds(objects) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  const extend = (x, y) => {
    if (!Number.isFinite(x) || !Number.isFinite(y)) return;
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  };
  objects.forEach((obj) => {
    if (obj.type === 'wall') {
      const thickness = Number(obj.thickness || obj.depth) || FALLBACK_WALL_THICKNESS;
      const start = obj.start || [0, 0];
      const end = obj.end || [0, 0];
      extend(start[0] - thickness, start[1] - thickness);
      extend(start[0] + thickness, start[1] + thickness);
      extend(end[0] - thickness, end[1] - thickness);
      extend(end[0] + thickness, end[1] + thickness);
    } else if (obj.type === 'furniture' || obj.type === 'door' || obj.type === 'window') {
      if (obj.x == null || obj.y == null) return;
      corners(rectOf(obj)).forEach(([x, y]) => extend(x, y));
    }
  });
  if (!Number.isFinite(minX)) return { minX: -100, minY: -100, maxX: 1300, maxY: 1700 };
  return { minX, minY, maxX, maxY };
}

export default function VacuumMap({ objects = [], state }) {
  const viewBox = useMemo(() => {
    const { minX, minY, maxX, maxY } = computeBounds(objects);
    const pad = 45;
    return {
      x: minX - pad,
      y: minY - pad,
      w: Math.max(100, maxX - minX + pad * 2),
      h: Math.max(100, maxY - minY + pad * 2),
    };
  }, [objects]);

  const trail = state?.trail || [];
  const path = state?.path || [];
  const dock = state?.dock;
  const position = state?.position;
  const robot = 17.5;

  const polyline = (points) => points.map((p) => p.join(',')).join(' ');
  const status = state?.status || 'idle';

  return (
    <svg
      className="vacuum-map"
      viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`}
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="扫地机器人清扫地图"
    >
      <defs>
        <pattern id="vacuum-bg-grid" width="100" height="100" patternUnits="userSpaceOnUse">
          <path d="M 100 0 L 0 0 0 100" fill="none" stroke="#334155" strokeWidth="1" strokeOpacity="0.35" />
        </pattern>
      </defs>
      <rect x={viewBox.x} y={viewBox.y} width={viewBox.w} height={viewBox.h} fill="url(#vacuum-bg-grid)" />

      {/* 地板/地毯等非障碍家具 */}
      {objects
        .filter((obj) => obj.type === 'furniture' && !NON_OBSTACLE_SUBTYPES.has(obj.subType))
        .map((obj) => {
          const r = rectOf(obj);
          if (r.w <= 0 || r.h <= 0) return null;
          return (
            <g key={obj.id} transform={`translate(${r.x} ${r.y}) rotate(${r.rotation})`}>
              <rect
                x={-r.w / 2}
                y={-r.h / 2}
                width={r.w}
                height={r.h}
                rx={6}
                fill={obj.color || '#64748b'}
                fillOpacity="0.5"
                stroke={obj.color || '#94a3b8'}
                strokeOpacity="0.85"
                strokeWidth="2"
              />
            </g>
          );
        })}

      {/* 门洞 */}
      {objects
        .filter((obj) => obj.type === 'door' && obj.x != null)
        .map((obj) => {
          const r = rectOf(obj);
          return (
            <g key={obj.id} transform={`translate(${r.x} ${r.y}) rotate(${r.rotation})`}>
              <rect x={-r.w / 2} y={-r.h / 2} width={r.w} height={r.h} fill="#8b5cf6" fillOpacity="0.28" />
            </g>
          );
        })}

      {/* 墙体 */}
      {objects
        .filter((obj) => obj.type === 'wall')
        .map((obj) => {
          const start = obj.start || [0, 0];
          const end = obj.end || [0, 0];
          const thickness = Number(obj.thickness || obj.depth) || FALLBACK_WALL_THICKNESS;
          return (
            <line
              key={obj.id}
              x1={start[0]}
              y1={start[1]}
              x2={end[0]}
              y2={end[1]}
              stroke="#cbd5e1"
              strokeWidth={thickness}
              strokeLinecap="butt"
              strokeOpacity="0.9"
            />
          );
        })}

      {/* 规划路径（虚线） */}
      {path.length > 1 && (
        <polyline
          points={polyline(path)}
          fill="none"
          stroke="#a78bfa"
          strokeWidth="2.5"
          strokeOpacity="0.35"
          strokeDasharray="10 10"
          strokeLinejoin="round"
        />
      )}

      {/* 已清扫轨迹 */}
      {trail.length > 1 && (
        <polyline
          points={polyline(trail)}
          fill="none"
          stroke="#22d3ee"
          strokeWidth="6"
          strokeOpacity="0.85"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      )}

      {/* 起始位 / 充电座 */}
      {dock && (
        <g>
          <rect
            x={dock.x - 20}
            y={dock.y - 20}
            width={40}
            height={40}
            rx={9}
            fill="#10b981"
            fillOpacity="0.22"
            stroke="#34d399"
            strokeWidth="2.5"
          />
          <text
            x={dock.x}
            y={dock.y + 6}
            textAnchor="middle"
            fontSize="18"
            fontWeight="700"
            fill="#6ee7b7"
          >
            充
          </text>
        </g>
      )}

      {/* 机器人 */}
      {position && (
        <g transform={`translate(${position.x} ${position.y}) rotate(${state?.heading || 0})`}>
          {(status === 'cleaning' || status === 'returning') && (
            <circle r={robot + 8} fill="none" stroke="#a78bfa" strokeWidth="2" className="vacuum-pulse" />
          )}
          <circle r={robot} fill="#8b5cf6" fillOpacity="0.35" stroke="#c4b5fd" strokeWidth="2.5" />
          <line x1="0" y1="0" x2={robot - 2} y2="0" stroke="#ede9fe" strokeWidth="3" strokeLinecap="round" />
          <circle r="4" fill="#f5f3ff" />
        </g>
      )}
    </svg>
  );
}

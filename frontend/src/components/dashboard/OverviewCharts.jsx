import React from 'react';

function niceBounds(values, padRatio = 0.16) {
  const list = (values || []).map(Number).filter(Number.isFinite);
  if (!list.length) return { min: 0, max: 1 };
  let min = Math.min(...list);
  let max = Math.max(...list);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const pad = (max - min) * padRatio;
  return { min: min - pad, max: max + pad };
}

function pointSeries(values, width, height, padding, bounds) {
  const list = values || [];
  if (!list.length) return [];
  const innerW = width - padding * 2;
  const innerH = height - padding * 2;
  const range = Math.max(0.0001, bounds.max - bounds.min);
  return list.map((value, index) => ({
    x: padding + (list.length === 1 ? innerW / 2 : (index / (list.length - 1)) * innerW),
    y: padding + (1 - (Number(value) - bounds.min) / range) * innerH,
  }));
}

function smoothLine(points) {
  if (!points.length) return '';
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
  let d = `M ${points[0].x.toFixed(2)} ${points[0].y.toFixed(2)}`;
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[i - 1] || points[i];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[i + 2] || p2;
    const t = 0.2;
    const c1x = p1.x + (p2.x - p0.x) * t;
    const c1y = p1.y + (p2.y - p0.y) * t;
    const c2x = p2.x - (p3.x - p1.x) * t;
    const c2y = p2.y - (p3.y - p1.y) * t;
    d += ` C ${c1x.toFixed(2)} ${c1y.toFixed(2)}, ${c2x.toFixed(2)} ${c2y.toFixed(2)}, ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`;
  }
  return d;
}

export function SparklineChart({
  values = [],
  secondary = null,
  color = '#2f9e6a',
  secondaryColor = '#9db7dc',
  height = 84,
  band = null,
  unit = '',
  uid = 'spark',
  grid = true,
}) {
  const width = 260;
  const pad = 8;
  const combined = secondary ? [...values, ...secondary] : values;
  const bounds = niceBounds(combined);
  if (band) {
    bounds.min = Math.min(bounds.min, band[0]);
    bounds.max = Math.max(bounds.max, band[1]);
  }
  const pts = pointSeries(values, width, height, pad, bounds);
  const secPts = secondary ? pointSeries(secondary, width, height, pad, bounds) : [];
  const line = smoothLine(pts);
  const secLine = secondary ? smoothLine(secPts) : '';
  const area = pts.length
    ? `${line} L ${pts[pts.length - 1].x.toFixed(2)} ${height - pad} L ${pts[0].x.toFixed(2)} ${height - pad} Z`
    : '';
  const bandY = band
    ? [
        pad + (1 - (band[1] - bounds.min) / (bounds.max - bounds.min)) * (height - pad * 2),
        pad + (1 - (band[0] - bounds.min) / (bounds.max - bounds.min)) * (height - pad * 2),
      ]
    : null;
  const last = pts[pts.length - 1];

  return (
    <svg
      className="ov-chart-svg"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      role="img"
      aria-label={`${unit || '趋势'} 折线图`}
      data-chart={uid}
    >
      <defs>
        <linearGradient id={`${uid}-fill`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.34" />
          <stop offset="100%" stopColor={color} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      {grid &&
        [0.32, 0.66].map((ratio) => (
          <line
            key={ratio}
            x1={pad}
            x2={width - pad}
            y1={height * ratio}
            y2={height * ratio}
            stroke="currentColor"
            strokeOpacity="0.1"
            strokeDasharray="3 5"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      {bandY && (
        <rect
          x={pad}
          y={Math.min(bandY[0], bandY[1])}
          width={width - pad * 2}
          height={Math.abs(bandY[1] - bandY[0])}
          rx="4"
          fill={color}
          opacity="0.09"
        />
      )}
      {area && <path d={area} fill={`url(#${uid}-fill)`} />}
      {secLine && (
        <path
          d={secLine}
          fill="none"
          stroke={secondaryColor}
          strokeWidth="1.4"
          strokeDasharray="4 4"
          vectorEffect="non-scaling-stroke"
        />
      )}
      {line && (
        <path
          d={line}
          fill="none"
          stroke={color}
          strokeWidth="2.2"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      )}
      {last && (
        <>
          <circle cx={last.x} cy={last.y} r="5" fill={color} opacity="0.18" vectorEffect="non-scaling-stroke" />
          <circle cx={last.x} cy={last.y} r="2.6" fill="#ffffff" stroke={color} strokeWidth="1.8" vectorEffect="non-scaling-stroke" />
        </>
      )}
    </svg>
  );
}

export function BarSpark({ values = [], color = '#5b9cf5', highlight = '#2f9e6a', height = 84, uid = 'bars' }) {
  const width = 260;
  const pad = 8;
  const list = values.length ? values : [0];
  const max = Math.max(...list, 0.0001);
  const innerW = width - pad * 2;
  const gap = 2;
  const barW = Math.max(2, (innerW - gap * (list.length - 1)) / list.length);
  const peak = list.indexOf(Math.max(...list));

  return (
    <svg
      className="ov-chart-svg"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      role="img"
      aria-label="柱状趋势图"
      data-chart={uid}
    >
      <defs>
        <linearGradient id={`${uid}-bar`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.9" />
          <stop offset="100%" stopColor={color} stopOpacity="0.38" />
        </linearGradient>
        <linearGradient id={`${uid}-peak`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={highlight} stopOpacity="0.95" />
          <stop offset="100%" stopColor={highlight} stopOpacity="0.45" />
        </linearGradient>
      </defs>
      {[0.33, 0.66].map((ratio) => (
        <line
          key={ratio}
          x1={pad}
          x2={width - pad}
          y1={height * ratio}
          y2={height * ratio}
          stroke="currentColor"
          strokeOpacity="0.1"
          strokeDasharray="3 5"
          vectorEffect="non-scaling-stroke"
        />
      ))}
      {list.map((value, index) => {
        const h = Math.max(2, (Number(value) / max) * (height - pad * 2));
        const x = pad + index * (barW + gap);
        const y = height - pad - h;
        return (
          <rect
            key={index}
            x={x}
            y={y}
            width={barW}
            height={h}
            rx={Math.min(3, barW / 2)}
            fill={`url(#${index === peak ? `${uid}-peak` : `${uid}-bar`})`}
          />
        );
      })}
    </svg>
  );
}

export function RadialGauge({ value = 0, max = 100, color = '#2f9e6a', size = 86, stroke = 8, children }) {
  const safeMax = max || 100;
  const ratio = Math.max(0, Math.min(1, Number(value) / safeMax));
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const center = size / 2;
  const angle = -90 + ratio * 270;
  const arcLength = circumference * 0.75;
  return (
    <svg
      className="ov-gauge"
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label="环形仪表"
    >
      <circle
        cx={center}
        cy={center}
        r={radius}
        fill="none"
        stroke="rgba(29,36,51,0.1)"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={`${arcLength} ${circumference}`}
        transform={`rotate(135 ${center} ${center})`}
      />
      <circle
        cx={center}
        cy={center}
        r={radius}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={`${arcLength * ratio} ${circumference}`}
        transform={`rotate(135 ${center} ${center})`}
        style={{ transition: 'stroke-dasharray 520ms cubic-bezier(.2,.9,.25,1.22)' }}
      />
      <circle
        cx={center + Math.cos(((angle + 135) * Math.PI) / 180) * radius}
        cy={center + Math.sin(((angle + 135) * Math.PI) / 180) * radius}
        r={stroke * 0.42}
        fill="#fff"
        stroke={color}
        strokeWidth="1.5"
      />
      {children && (
        <foreignObject x="0" y="0" width={size} height={size}>
          <div className="ov-gauge-center">{children}</div>
        </foreignObject>
      )}
    </svg>
  );
}

export function EnergyFlowChart({ water, electric, distribution }) {
  const width = 420;
  const height = 240;
  const center = { x: 210, y: 124 };
  const homeKwh = electric.todayKwh;
  const waterLiters = Math.round(water.todayM3 * 1000);
  const cat = (key, fallback) => distribution.find((item) => item.key === key) || { value: fallback, color: '#9db7dc' };

  const nodes = [
    {
      key: 'grid',
      x: 76,
      y: 60,
      r: 31,
      name: '电表',
      value: `${homeKwh.toFixed(2)}`,
      unit: 'kWh',
      color: '#2f9e6a',
      side: 'left',
    },
    {
      key: 'water',
      x: 76,
      y: 188,
      r: 31,
      name: '水表',
      value: `${waterLiters}`,
      unit: 'L',
      color: '#5b9cf5',
      side: 'left',
    },
    {
      key: 'ac',
      x: 334,
      y: 50,
      r: 29,
      name: '空调',
      value: cat('ac', homeKwh * 0.38).value.toFixed(2),
      unit: 'kWh',
      color: '#52bb83',
      side: 'right',
    },
    {
      key: 'light',
      x: 362,
      y: 128,
      r: 28,
      name: '照明',
      value: cat('light', homeKwh * 0.22).value.toFixed(2),
      unit: 'kWh',
      color: '#e9b65e',
      side: 'right',
    },
    {
      key: 'socket',
      x: 334,
      y: 204,
      r: 28,
      name: '插座',
      value: cat('socket', homeKwh * 0.2).value.toFixed(2),
      unit: 'kWh',
      color: '#63b6e8',
      side: 'right',
    },
  ];

  const linkPath = (node) => {
    const dx = center.x - node.x;
    const dy = center.y - node.y;
    const len = Math.hypot(dx, dy) || 1;
    const ux = dx / len;
    const uy = dy / len;
    const sx = node.x + ux * (node.r + 3);
    const sy = node.y + uy * (node.r + 3);
    const ex = center.x - ux * 47;
    const ey = center.y - uy * 47;
    const mx = (sx + ex) / 2 + (node.side === 'left' ? -12 : 10);
    const my = (sy + ey) / 2;
    return {
      d: `M ${sx} ${sy} Q ${mx} ${my} ${ex} ${ey}`,
      dot: { x: mx * 0.45 + sx * 0.55, y: my * 0.45 + sy * 0.55 },
    };
  };

  return (
    <svg
      className="ov-flow-svg"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="能源分布图"
      data-testid="energy-flow-chart"
    >
      <defs>
        <radialGradient id="ov-flow-home" cx="50%" cy="35%" r="80%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#d9efe4" />
        </radialGradient>
      </defs>
      {nodes.map((node) => {
        const link = linkPath(node);
        return (
          <g key={`link-${node.key}`}>
            <path
              d={link.d}
              fill="none"
              stroke={node.color}
              strokeOpacity="0.55"
              strokeWidth="2"
              strokeLinecap="round"
            />
            <circle cx={link.dot.x} cy={link.dot.y} r="3" fill={node.color} opacity="0.85" />
            <circle cx={link.dot.x} cy={link.dot.y} r="6" fill={node.color} opacity="0.16" />
          </g>
        );
      })}
      <circle cx={center.x} cy={center.y} r="45" fill="url(#ov-flow-home)" stroke="#2f9e6a" strokeWidth="2.5" />
      <circle cx={center.x} cy={center.y} r="52" fill="none" stroke="#52bb83" strokeOpacity="0.22" strokeWidth="1" strokeDasharray="3 4" />
      <text x={center.x} y={center.y - 10} textAnchor="middle" className="ov-flow-home-label">
        家庭
      </text>
      <text x={center.x} y={center.y + 10} textAnchor="middle" className="ov-flow-value">
        {homeKwh.toFixed(2)}
      </text>
      <text x={center.x} y={center.y + 25} textAnchor="middle" className="ov-flow-unit">
        今日 kWh
      </text>
      {nodes.map((node) => (
        <g key={node.key}>
          <circle cx={node.x} cy={node.y} r={node.r + 5} fill={node.color} opacity="0.10" />
          <circle cx={node.x} cy={node.y} r={node.r} fill="rgba(255,255,255,0.86)" stroke={node.color} strokeWidth="2.2" />
          <text x={node.x} y={node.y - 9} textAnchor="middle" className="ov-flow-node-label">
            {node.name}
          </text>
          <text x={node.x} y={node.y + 8} textAnchor="middle" className="ov-flow-value">
            {node.value}
          </text>
          <text x={node.x} y={node.y + 20} textAnchor="middle" className="ov-flow-unit">
            {node.unit}
          </text>
        </g>
      ))}
    </svg>
  );
}

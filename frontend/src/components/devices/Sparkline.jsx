import React from 'react';

export default function Sparkline({ points, width = 220, height = 48, color = '#a78bfa', unit = '' }) {
  const values = (points || []).map((point) => Number(point)).filter((value) => !Number.isNaN(value));
  if (values.length < 2) {
    return <div className="sparkline-empty">暂无足够历史数据</div>;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const stepX = width / (values.length - 1);
  const coords = values.map((value, index) => {
    const x = index * stepX;
    const y = height - ((value - min) / span) * (height - 6) - 3;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  return (
    <div className="sparkline">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
        <polyline
          fill="none"
          stroke={color}
          strokeWidth="2"
          strokeLinejoin="round"
          strokeLinecap="round"
          points={coords.join(' ')}
        />
      </svg>
      <div className="sparkline-scale">
        <span>{min.toFixed(1)}{unit}</span>
        <span>{max.toFixed(1)}{unit}</span>
      </div>
    </div>
  );
}

import React from 'react';
import { useUIStore } from '../../store/useUIStore';
import { Ruler, Layers, RotateCcw, Eye, EyeOff, Gauge } from 'lucide-react';

export default function BottomBar() {
  const {
    isMeasuring,
    setIsMeasuring,
    setMeasurePoints,
    setPan,
    setZoom,
    activeFloor,
    setActiveFloor,
    measurementUnit,
    setMeasurementUnit,
    xrayWalls,
    toggleXrayWalls,
    renderQuality,
    setRenderQuality,
  } = useUIStore();

  const handleMeasureToggle = () => {
    if (isMeasuring) {
      setMeasurePoints([]);
    }
    setIsMeasuring(!isMeasuring);
  };

  const handleResetView = () => {
    setPan({ x: 0, y: 0 });
    setZoom(1);
  };

  return (
    <div className="bottom-bar glass">
      <button
        className={`bottom-btn ${isMeasuring ? 'active-primary' : ''}`}
        onClick={handleMeasureToggle}
        data-tooltip="测量工具"
      >
        <Ruler size={16} /> 测量
      </button>

      <div className="bottom-divider" />

      <button className="bottom-btn" onClick={handleResetView}>
        <RotateCcw size={16} /> 重置视图
      </button>

      <div className="bottom-divider" />

      <button
        className={`bottom-btn ${xrayWalls ? 'active-primary' : ''}`}
        onClick={toggleXrayWalls}
        data-tooltip="墙体半透明，便于查看室内家具"
      >
        {xrayWalls ? <Eye size={16} /> : <EyeOff size={16} />} 透视墙体
      </button>

      <div className="bottom-divider" />

      <div className="floor-selector">
        <Gauge size={16} style={{ color: 'var(--text-secondary)' }} />
        <select
          className="floor-select"
          aria-label="渲染画质"
          value={renderQuality}
          onChange={(event) => setRenderQuality(event.target.value)}
        >
          <option value="high">画质 高</option>
          <option value="medium">画质 中</option>
          <option value="low">画质 低</option>
        </select>
      </div>

      <div className="floor-selector">
        <Layers size={16} style={{ color: 'var(--text-secondary)' }} />
        <select
          className="floor-select"
          value={activeFloor}
          onChange={(event) => setActiveFloor(Number(event.target.value))}
        >
          <option value={1}>一层</option>
          <option value={2}>二层</option>
          <option value={3}>屋顶</option>
        </select>
      </div>

      <div className="floor-selector">
        <select
          className="floor-select"
          aria-label="测量单位"
          value={measurementUnit}
          onChange={(event) => setMeasurementUnit(event.target.value)}
        >
          <option value="metric">米</option>
          <option value="imperial">英尺</option>
        </select>
      </div>
    </div>
  );
}

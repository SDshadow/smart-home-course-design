import React from 'react';
import {
  Trash2,
  ChevronUp,
  ChevronDown,
  Copy,
  Move,
  RotateCw,
  Maximize2,
  Palette,
  Box,
} from 'lucide-react';
import { useDesignStore } from '../../store/useDesignStore';
import { useCatalogStore } from '../../store/useCatalogStore';
import { useDeviceStore } from '../../store/useDeviceStore';
import CapabilityControl from '../devices/CapabilityControl';

const TYPE_LABELS = { wall: '墙体', furniture: '家具', door: '门', window: '窗' };

export default function PropertiesPanel() {
  const {
    objects,
    selectedIds,
    updateObjectWithHistory,
    removeObject,
    removeObjects,
    bringForward,
    sendBackward,
    duplicateSelected,
  } = useDesignStore();
  const rooms = useCatalogStore((state) => state.rooms);
  const loadCatalog = useCatalogStore((state) => state.load);
  const deviceByObjectId = useDeviceStore((state) => state.byObjectId);

  React.useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const selectedObjects = objects.filter((obj) => selectedIds.includes(obj.id));

  if (selectedObjects.length === 0) {
    return (
      <div
        className="properties-panel"
        style={{
          background: 'var(--panel-bg)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <div style={{ textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem', lineHeight: 1.6 }}>
          <div className="empty-state-icon" style={{ margin: '0 auto 16px' }}>
            <Box size={22} />
          </div>
          <div style={{ fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '4px' }}>未选择对象</div>
          <div style={{ fontSize: '0.72rem' }}>在画布中点击对象以查看和编辑属性</div>
        </div>
      </div>
    );
  }

  if (selectedObjects.length > 1) {
    return (
      <div className="properties-panel animate-fade-in" style={{ background: 'var(--panel-bg)' }}>
        <h3 className="panel-title" style={{ marginBottom: '1.25rem' }}>
          已选择 {selectedObjects.length} 个对象
        </h3>
        <div style={{ display: 'flex', gap: '8px', marginTop: '1rem' }}>
          <button className="btn btn-primary" style={{ flex: 1, borderRadius: 'var(--radius-md)' }} onClick={duplicateSelected}>
            <Copy size={14} /> 复制
          </button>
          <button
            className="btn btn-danger"
            style={{ flex: 1, borderRadius: 'var(--radius-md)' }}
            onClick={() => removeObjects(selectedIds)}
          >
            <Trash2 size={14} /> 删除
          </button>
        </div>
      </div>
    );
  }

  const selectedObj = selectedObjects[0];
  const isWall = selectedObj.type === 'wall';
  const boundDevice = deviceByObjectId[selectedObj.id] || null;
  const boundCapabilities = boundDevice
    ? Object.entries(boundDevice.capabilities || {}).filter(
        ([, schema]) => schema && schema.writable !== false,
      )
    : [];

  const handleNumberChange = (field, value) => {
    updateObjectWithHistory(selectedObj.id, {
      [field]: Number.isFinite(Number(value)) ? Number(value) : 0,
    });
  };

  return (
    <div className="properties-panel animate-fade-in" style={{ background: 'var(--panel-bg)' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          paddingBottom: '1rem',
          borderBottom: '1px solid var(--border-subtle)',
          marginBottom: '0.25rem',
        }}
      >
        <div>
          <h3 className="panel-title" style={{ margin: 0 }}>
            {selectedObj.name || selectedObj.type}
          </h3>
          <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', fontWeight: 500, marginTop: '2px', display: 'block' }}>
            {selectedObj.type === 'wall' ? '墙体' : TYPE_LABELS[selectedObj.type] || selectedObj.type}
            {selectedObj.subType ? ` | ${selectedObj.subType}` : ''}
          </span>
        </div>
        <div style={{ display: 'flex', gap: '2px' }}>
          <button className="btn-icon tooltip-container" data-tooltip="复制" onClick={duplicateSelected}>
            <Copy size={14} />
          </button>
          <button className="btn-icon tooltip-container" data-tooltip="上移一层" onClick={() => bringForward(selectedObj.id)}>
            <ChevronUp size={14} />
          </button>
          <button className="btn-icon tooltip-container" data-tooltip="下移一层" onClick={() => sendBackward(selectedObj.id)}>
            <ChevronDown size={14} />
          </button>
          <button className="btn-icon" style={{ color: 'var(--danger)' }} onClick={() => removeObject(selectedObj.id)}>
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
        {!isWall && (
          <div className="prop-section">
            <div className="prop-label">所属房间</div>
            <select
              className="prop-input"
              value={selectedObj.roomId || ''}
              onChange={(event) =>
                updateObjectWithHistory(selectedObj.id, {
                  roomId: event.target.value ? Number(event.target.value) : null,
                })
              }
            >
              <option value="">未分配</option>
              {rooms.map((room) => (
                <option key={room.id} value={room.id}>
                  {room.name}
                </option>
              ))}
            </select>
          </div>
        )}
        {!isWall && boundDevice && (
          <div className="prop-section">
            <div className="prop-section-header">
              <div
                className="prop-section-icon"
                style={{ background: 'rgba(34, 197, 94, 0.1)', color: '#86efac' }}
              >
                <Box size={13} />
              </div>
              <div className="prop-label" style={{ marginBottom: 0 }}>
                设备控制
              </div>
            </div>
            <div
              className="prop-device-line"
              style={
                boundDevice.online
                  ? undefined
                  : { background: 'rgba(239, 68, 68, 0.1)', color: '#fca5a5' }
              }
            >
              {boundDevice.name || '已绑定设备'} · {boundDevice.online ? '在线' : '离线'}
            </div>
            {boundCapabilities.length > 0 ? (
              <div className="cap-list" style={{ marginTop: 10 }}>
                {boundCapabilities.map(([key, schema]) => (
                  <CapabilityControl
                    key={key}
                    device={boundDevice}
                    capability={key}
                    schema={schema}
                  />
                ))}
              </div>
            ) : (
              <div className="muted" style={{ marginTop: 8 }}>
                该设备暂无可控制的能力
              </div>
            )}
          </div>
        )}
        {!isWall && (
          <div className="prop-section">
            <div className="prop-section-header">
              <div className="prop-section-icon">
                <Maximize2 size={13} />
              </div>
              <div className="prop-label" style={{ marginBottom: 0 }}>
                尺寸
              </div>
            </div>
            <div className="prop-grid-3">
              <div>
                <label className="prop-sub-label">宽</label>
                <input type="number" className="prop-input" value={selectedObj.width || 0} onChange={(event) => handleNumberChange('width', event.target.value)} />
              </div>
              <div>
                <label className="prop-sub-label">长</label>
                <input type="number" className="prop-input" value={selectedObj.height || 0} onChange={(event) => handleNumberChange('height', event.target.value)} />
              </div>
              <div>
                <label className="prop-sub-label">高</label>
                <input type="number" className="prop-input" value={selectedObj.depth || 0} onChange={(event) => handleNumberChange('depth', event.target.value)} />
              </div>
            </div>
          </div>
        )}

        {!isWall && selectedObj.attachedTo && (
          <div className="prop-section">
            <div className="prop-section-header">
              <div className="prop-section-icon" style={{ background: 'rgba(16, 185, 129, 0.08)', color: '#10B981' }}>
                <Box size={13} />
              </div>
              <div className="prop-label" style={{ marginBottom: 0 }}>
                约束
              </div>
            </div>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                background: 'rgba(16, 185, 129, 0.06)',
                border: '1px solid rgba(16, 185, 129, 0.15)',
                borderRadius: 'var(--radius-sm)',
                padding: '8px 10px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ fontSize: '10px' }} aria-hidden="true">贴墙</span>
                <span style={{ fontSize: '0.72rem', fontWeight: 600, color: '#10B981' }}>已贴墙</span>
              </div>
              <button
                className="btn-icon"
                style={{ padding: '4px', color: 'var(--text-muted)', fontSize: '0.65rem' }}
                onClick={() => updateObjectWithHistory(selectedObj.id, { attachedTo: null })}
                title="解除贴墙"
              >
                ×
              </button>
            </div>
          </div>
        )}

        <div className="prop-section">
          <div className="prop-section-header">
            <div className="prop-section-icon">
              <Move size={13} />
            </div>
            <div className="prop-label" style={{ marginBottom: 0 }}>
              位置
            </div>
          </div>
          <div className="prop-grid-3">
            {isWall ? (
              <>
                <div>
                  <label className="prop-sub-label">X1</label>
                  <input type="number" className="prop-input" value={selectedObj.start?.[0] || 0} readOnly />
                </div>
                <div>
                  <label className="prop-sub-label">Y1</label>
                  <input type="number" className="prop-input" value={selectedObj.start?.[1] || 0} readOnly />
                </div>
                <div>
                  <label className="prop-sub-label">长度</label>
                  <input
                    type="number"
                    className="prop-input"
                    value={
                      selectedObj.start && selectedObj.end
                        ? Math.round(
                            Math.hypot(
                              selectedObj.end[0] - selectedObj.start[0],
                              selectedObj.end[1] - selectedObj.start[1],
                            ),
                          )
                        : 0
                    }
                    readOnly
                  />
                </div>
              </>
            ) : (
              <>
                <div>
                  <label className="prop-sub-label">X</label>
                  <input type="number" className="prop-input" value={Math.round(selectedObj.x || 0)} onChange={(event) => handleNumberChange('x', event.target.value)} />
                </div>
                <div>
                  <label className="prop-sub-label">Y</label>
                  <input type="number" className="prop-input" value={Math.round(selectedObj.y || 0)} onChange={(event) => handleNumberChange('y', event.target.value)} />
                </div>
                <div>
                  <label className="prop-sub-label">Z</label>
                  <input type="number" className="prop-input" value={0} readOnly />
                </div>
              </>
            )}
          </div>
        </div>

        {!isWall && (
          <div className="prop-section">
            <div className="prop-section-header">
              <div className="prop-section-icon">
                <RotateCw size={13} />
              </div>
              <div className="prop-label" style={{ marginBottom: 0 }}>
                旋转
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <input
                type="range"
                min="0"
                max="360"
                step="15"
                className="prop-slider"
                value={selectedObj.rotation || 0}
                onChange={(event) => handleNumberChange('rotation', event.target.value)}
                style={{ flex: 1 }}
              />
              <div
                style={{
                  minWidth: '48px',
                  textAlign: 'center',
                  fontSize: '0.8rem',
                  fontWeight: 700,
                  color: 'var(--primary-light)',
                  background: 'rgba(124,58,237,0.08)',
                  padding: '4px 8px',
                  borderRadius: 'var(--radius-xs)',
                }}
              >
                {selectedObj.rotation || 0} °
              </div>
            </div>
          </div>
        )}

        {!isWall && (
          <div className="prop-section">
            <div className="prop-section-header">
              <div className="prop-section-icon">
                <Palette size={13} />
              </div>
              <div className="prop-label" style={{ marginBottom: 0 }}>
                颜色
              </div>
            </div>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {['#ffffff', '#f43f5e', '#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#14b8a6'].map((color) => (
                <button
                  key={color}
                  className="color-swatch"
                  style={{
                    backgroundColor: color,
                    boxShadow:
                      selectedObj.color === color
                        ? `0 0 0 2px var(--primary), 0 0 12px ${color}44`
                        : 'var(--shadow-xs)',
                    transform: selectedObj.color === color ? 'scale(1.15)' : 'scale(1)',
                  }}
                  onClick={() => updateObjectWithHistory(selectedObj.id, { color })}
                />
              ))}
            </div>
          </div>
        )}

      </div>
    </div>
  );
}

import React from 'react';
import { Link } from 'react-router-dom';
import { useUIStore } from '../../store/useUIStore';
import { useDesignStore } from '../../store/useDesignStore';
import { useFloorplanStore } from '../../store/useFloorplanStore';
import {
  Undo,
  Redo,
  Download,
  Save,
  Wand2,
  FolderOpen,
  Sparkles,
  SlidersHorizontal,
  Boxes,
  Clapperboard,
  Thermometer,
  Settings,
} from 'lucide-react';

export default function TopBar() {
  const { projectName, setProjectName, viewMode, setViewMode } = useUIStore();
  const { objects, undo, redo, importDesign, past, future } = useDesignStore();
  const syncStatus = useFloorplanStore((state) => state.status);
  const syncMessage = useFloorplanStore((state) => state.message);
  const lastSavedAt = useFloorplanStore((state) => state.lastSavedAt);
  const fileInputRef = React.useRef(null);
  const [statusText, setStatusText] = React.useState('');

  const canUndo = past.length > 0;
  const canRedo = future.length > 0;

  React.useEffect(() => {
    if (!statusText) return undefined;
    const timeout = window.setTimeout(() => setStatusText(''), 2200);
    return () => window.clearTimeout(timeout);
  }, [statusText]);

  const handleSave = () => {
    const payload = {
      version: 1,
      projectName,
      savedAt: new Date().toISOString(),
      objects,
    };

    localStorage.setItem('home3d_design', JSON.stringify(payload));
    const button = document.getElementById('save-btn');
    if (button) {
      button.style.color = '#10B981';
      setTimeout(() => {
        button.style.color = '';
      }, 800);
    }
    setStatusText('已保存到本地（服务端自动同步）');
  };

  const handleOpenClick = () => {
    fileInputRef.current?.click();
  };

  const handleOpenFile = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    try {
      const raw = await file.text();
      const data = JSON.parse(raw);
      importDesign(data);
      if (data.projectName) setProjectName(data.projectName);
      setStatusText('户型已导入');
    } catch {
      setStatusText('文件格式不正确');
    } finally {
      event.target.value = '';
    }
  };

  const handleExport = () => {
    const payload = {
      version: 1,
      projectName,
      exportedAt: new Date().toISOString(),
      objects,
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const safeName = projectName.trim().replace(/[^a-z0-9\u4e00-\u9fa5-_]+/gi, '-').replace(/^-+|-+$/g, '') || '我的家';

    link.href = url;
    link.download = `${safeName}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setStatusText('户型已导出');
  };

  return (
    <div className="topbar glass">
      <input
        ref={fileInputRef}
        type="file"
        accept=".json,application/json"
        onChange={handleOpenFile}
        style={{ display: 'none' }}
      />

      <div style={{ display: 'flex', alignItems: 'center', gap: '14px', minWidth: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', whiteSpace: 'nowrap' }}>
          <div
            style={{
              width: '28px',
              height: '28px',
              borderRadius: 'var(--radius-sm)',
              background: 'var(--primary-gradient)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 2px 8px var(--primary-glow)',
            }}
          >
            <Sparkles size={14} color="white" />
          </div>
          <span
            style={{
              fontWeight: 800,
              fontSize: '1rem',
              letterSpacing: '-0.03em',
              background: 'var(--primary-gradient)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            智居管家
          </span>
        </div>

        <div style={{ width: '1px', height: '20px', background: 'var(--border-color)' }} />

        <input
          type="text"
          value={projectName}
          onChange={(event) => setProjectName(event.target.value)}
          className="project-name-input"
        />
      </div>

      <div className="view-toggle">
        <button
          className={`view-toggle-btn ${viewMode === '2D' ? 'active' : ''}`}
          onClick={() => setViewMode('2D')}
          data-testid="view-toggle-2d"
        >
          2D 平面
        </button>
        <button
          className={`view-toggle-btn ${viewMode === '3D' ? 'active' : ''}`}
          onClick={() => setViewMode('3D')}
          data-testid="view-toggle-3d"
        >
          3D 视图
        </button>
      </div>

      <span className={`sync-pill ${syncStatus}`} title={syncMessage || '户型自动保存状态'}>
        {syncStatus === 'saving'
          ? '保存中…'
          : syncStatus === 'synced'
            ? `已同步${lastSavedAt ? ` ${new Date(lastSavedAt).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}` : ''}`
            : syncStatus === 'loading'
              ? '加载中…'
              : syncStatus === 'conflict'
                ? '版本冲突'
                : '保存失败'}
      </span>

      <div className="topbar-nav">
        <Link className="btn-icon tooltip-container" data-tooltip="设备中心" to="/devices">
          <SlidersHorizontal size={15} />
        </Link>
        <Link className="btn-icon tooltip-container" data-tooltip="实体" to="/entities">
          <Boxes size={15} />
        </Link>
        <Link className="btn-icon tooltip-container" data-tooltip="场景" to="/scenes">
          <Clapperboard size={15} />
        </Link>
        <Link className="btn-icon tooltip-container" data-tooltip="环境" to="/environment">
          <Thermometer size={15} />
        </Link>
        <Link className="btn-icon tooltip-container" data-tooltip="设置" to="/settings">
          <Settings size={15} />
        </Link>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexShrink: 0 }}>
        <button
          className="btn-icon tooltip-container"
          data-tooltip="撤销"
          onClick={undo}
          disabled={!canUndo}
          style={{ opacity: canUndo ? 1 : 0.25, cursor: canUndo ? 'pointer' : 'not-allowed' }}
        >
          <Undo size={15} />
        </button>
        <button
          className="btn-icon tooltip-container"
          data-tooltip="重做"
          onClick={redo}
          disabled={!canRedo}
          style={{ opacity: canRedo ? 1 : 0.25, cursor: canRedo ? 'pointer' : 'not-allowed' }}
        >
          <Redo size={15} />
        </button>

        <div style={{ width: '1px', height: '20px', background: 'var(--border-color)', margin: '0 4px' }} />

        <button
          id="save-btn"
          className="btn-icon tooltip-container"
          data-tooltip="保存"
          onClick={handleSave}
          data-testid="save-project"
        >
          <Save size={15} />
        </button>
        <button className="btn-icon tooltip-container" data-tooltip="导入户型 JSON" onClick={handleOpenClick}>
          <FolderOpen size={15} />
        </button>
        <button className="btn-icon tooltip-container" data-tooltip="导出户型 JSON" onClick={handleExport}>
          <Download size={15} />
        </button>

        <Link
          to="/devices"
          className="btn btn-primary btn-glow"
          style={{
            padding: '7px 16px',
            fontSize: '0.73rem',
            marginLeft: '6px',
            borderRadius: 'var(--radius-full)',
            background: 'var(--primary-gradient)',
            letterSpacing: '0.01em',
            textDecoration: 'none',
          }}
        >
          <Wand2 size={13} /> 智能控制
        </Link>
      </div>

      {statusText && (
        <div
          style={{
            position: 'absolute',
            left: '50%',
            bottom: '-42px',
            transform: 'translateX(-50%)',
            background: 'rgba(11, 15, 26, 0.88)',
            border: '1px solid rgba(148, 163, 184, 0.12)',
            borderRadius: '999px',
            padding: '8px 12px',
            color: 'var(--text-primary)',
            fontSize: '0.74rem',
            fontWeight: 600,
            boxShadow: 'var(--shadow-md)',
            backdropFilter: 'blur(10px)',
            pointerEvents: 'none',
            zIndex: 40,
          }}
        >
          {statusText}
        </div>
      )}
    </div>
  );
}

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Activity, Battery, Home, MapPin, Pause, Play, Sparkles, Timer, Trash2, Upload } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import VacuumMap from '../components/devices/VacuumMap';
import { floorplanApi, vacuumApi } from '../api/endpoints';
import { useAuthStore } from '../store/useAuthStore';
import { can } from '../utils/permissions';

const ACTIVE_STATUSES = new Set(['cleaning', 'returning']);
const STATUS_LABELS = {
  idle: '待机',
  cleaning: '清扫中',
  paused: '已暂停',
  returning: '回充中',
  docked: '已回到起始位',
  error: '故障',
};

const num = (value, digits = 0) =>
  Number.isFinite(Number(value)) ? Number(value).toFixed(digits) : '—';

function parseRouteFile(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error('路线文件不是有效的 JSON 文件');
  }
  let name = '';
  let rawPoints = null;
  if (Array.isArray(data)) {
    rawPoints = data;
  } else if (data && Array.isArray(data.points)) {
    rawPoints = data.points;
    name = data.name || '';
  } else if (data && data.type === 'LineString' && Array.isArray(data.coordinates)) {
    rawPoints = data.coordinates;
    name = data.name || '';
  } else if (data && Array.isArray(data.route)) {
    rawPoints = data.route;
    name = data.name || '';
  }
  if (!Array.isArray(rawPoints)) {
    throw new Error('路线文件需包含 points 数组（或 GeoJSON LineString）');
  }
  const points = rawPoints.map((p) => {
    if (Array.isArray(p) && p.length >= 2) return [Number(p[0]), Number(p[1])];
    if (p && typeof p === 'object') return [Number(p.x), Number(p.y)];
    return [NaN, NaN];
  });
  if (points.some(([x, y]) => !Number.isFinite(x) || !Number.isFinite(y))) {
    throw new Error('路线点坐标必须是数字');
  }
  if (points.length < 2) {
    throw new Error('路线至少需要 2 个点');
  }
  return { name: String(name).slice(0, 64), points };
}

export default function Vacuum() {
  const user = useAuthStore((item) => item.user);
  const canControl = can(user, 'control');
  const [state, setState] = useState(null);
  const [objects, setObjects] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [loading, setLoading] = useState(true);
  const fileRef = useRef(null);
  const epochRef = useRef(0);

  const load = useCallback(async () => {
    const epoch = epochRef.current;
    try {
      const data = await vacuumApi.state();
      if (epoch !== epochRef.current) return null;
      setState(data);
      setError('');
      return data;
    } catch (err) {
      setError(err.detail || '扫地机器人状态加载失败');
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    floorplanApi
      .get()
      .then((data) => setObjects(data?.data?.objects || []))
      .catch(() => setObjects([]));
  }, []);

  useEffect(() => {
    let alive = true;
    let timer = null;
    const tick = async () => {
      const data = await load();
      if (!alive) return;
      const active = data && ACTIVE_STATUSES.has(data.status);
      timer = window.setTimeout(tick, active ? 700 : 2500);
    };
    tick();
    return () => {
      alive = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [load]);

  const run = async (name, action) => {
    if (busy) return;
    setBusy(name);
    try {
      const data = await action();
      if (data) setState(data);
      setError('');
    } catch (err) {
      setError(err.detail || '操作失败');
    } finally {
      setBusy('');
    }
  };

  const runRoute = async (action) => {
    if (busy) return;
    epochRef.current += 1;
    setBusy('route');
    try {
      await action();
      await load();
      setError('');
    } catch (err) {
      setError(err.detail || err.message || '路线操作失败');
    } finally {
      setBusy('');
    }
  };

  const onPickRouteFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    let parsed;
    try {
      parsed = parseRouteFile(await file.text());
    } catch (err) {
      setError(err.message || '路线文件解析失败');
      return;
    }
    const routeName = parsed.name || file.name.replace(/\.json$/i, '') || '自定义路线';
    await runRoute(() => vacuumApi.importRoute({ name: routeName, points: parsed.points }));
  };

  const status = state?.status || 'idle';
  const statusLabel = state?.statusLabel || STATUS_LABELS[status] || status;
  const battery = Number(state?.battery ?? 0);
  const coverage = Number(state?.coverage ?? 0);
  const progress = Math.max(0, Math.min(1, Number(state?.progress ?? 0)));
  const completed = Boolean(state?.completed) && status === 'docked';
  const disabled = !canControl || Boolean(busy);
  const dock = state?.dock;
  const routeInfo = state?.route;
  const routeSource = routeInfo?.source === 'custom' ? 'custom' : 'auto';

  const renderActions = () => {
    if (status === 'cleaning' || status === 'returning') {
      return (
        <>
          {status === 'cleaning' && (
            <button
              type="button"
              className="btn-primary"
              disabled={disabled}
              onClick={() => run('pause', vacuumApi.pause)}
            >
              <Pause size={16} /> 暂停
            </button>
          )}
          <button
            type="button"
            className="btn-ghost"
            disabled={disabled}
            onClick={() => run('dock', vacuumApi.dock)}
          >
            <Home size={16} /> 回充
          </button>
        </>
      );
    }
    if (status === 'paused') {
      return (
        <>
          <button
            type="button"
            className="btn-primary"
            disabled={disabled}
            onClick={() => run('resume', vacuumApi.resume)}
          >
            <Play size={16} /> 继续
          </button>
          <button
            type="button"
            className="btn-ghost"
            disabled={disabled}
            onClick={() => run('dock', vacuumApi.dock)}
          >
            <Home size={16} /> 回充
          </button>
        </>
      );
    }
    return (
      <button
        type="button"
        className="btn-primary"
        disabled={disabled}
        onClick={() => run('start', () => vacuumApi.start())}
      >
        <Play size={16} /> 开始清扫
      </button>
    );
  };

  const summaryRows = [
    ['当前状态', statusLabel],
    ['起始位置', state?.livingRoom || '客厅'],
    [
      '路线来源',
      routeSource === 'custom'
        ? `导入「${routeInfo?.name || '自定义路线'}」（${Number(routeInfo?.points) || 0} 个点）`
        : '自动规划',
    ],
    ['充电座坐标', dock ? `(${num(dock.x, 1)}, ${num(dock.y, 1)})` : '—'],
    ['电量', `${num(battery, 0)}%`],
    ['已清扫面积', `${num(state?.cleanedAreaM2, 1)} / ${num(state?.totalAreaM2, 1)} m²`],
    ['已行驶距离', `${num(state?.distanceM, 1)} m`],
    ['已运行时长', `${num(state?.durationS, 0)} 秒`],
  ];

  return (
    <div className="app-page">
      <AppNav />
      <div className="page-body">
        <div className="page-heading">
          <div>
            <h2>扫地机器人</h2>
            <p>
              从充电座出发，自动规划覆盖路径或按导入路线清扫，避开硬性家具，完成后返回起始位充电。
            </p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <input
              ref={fileRef}
              type="file"
              accept=".json,application/json"
              style={{ display: 'none' }}
              onChange={onPickRouteFile}
            />
            <button
              type="button"
              className="btn-ghost"
              disabled={disabled}
              onClick={() => fileRef.current?.click()}
            >
              <Upload size={16} /> 导入路线
            </button>
            {routeSource === 'custom' && (
              <button
                type="button"
                className="btn-ghost"
                disabled={disabled}
                onClick={() => runRoute(vacuumApi.clearRoute)}
              >
                <Trash2 size={16} /> 清除路线
              </button>
            )}
            {renderActions()}
          </div>
        </div>

        {!canControl && (
          <div className="alert info">
            当前角色仅可查看扫地机器人状态，控制需要「控制」权限。
          </div>
        )}
        {error && <div className="alert error">{error}</div>}
        {state?.error && <div className="alert error">{state.error}</div>}
        {routeInfo?.error && (
          <div className="alert error">路线图导入失败，已回退自动规划：{routeInfo.error}</div>
        )}
        {completed && (
          <div className="alert success">
            <Sparkles size={16} style={{ verticalAlign: '-3px', marginRight: 6 }} />
            清扫完成，已回到客厅起始位充电（覆盖率 {num(coverage * 100, 1)}%）。
          </div>
        )}

        <div className="stat-row">
          <div className="stat-card">
            <Activity size={18} />
            <strong>{loading ? '…' : statusLabel}</strong>
            <span>运行状态</span>
          </div>
          <div className="stat-card">
            <Battery size={18} />
            <strong>{num(battery, 0)}%</strong>
            <span>电量</span>
          </div>
          <div className="stat-card">
            <MapPin size={18} />
            <strong>{num(coverage * 100, 1)}%</strong>
            <span>清扫覆盖率</span>
          </div>
          <div className="stat-card">
            <Timer size={18} />
            <strong>{num(state?.cleanedAreaM2, 1)} m²</strong>
            <span>已清扫面积</span>
          </div>
        </div>

        <div className="vacuum-layout" style={{ marginTop: 16 }}>
          <div className="panel vacuum-map-panel">
            {objects.length > 0 ? (
              <VacuumMap objects={objects} state={state} />
            ) : (
              <div className="vacuum-map vacuum-map-empty">正在加载户型图…</div>
            )}
            <div className="vacuum-legend">
              <span>
                <i className="vacuum-dot" style={{ background: '#22d3ee' }} /> 清扫轨迹
              </span>
              <span>
                <i className="vacuum-dot" style={{ background: '#a78bfa' }} /> 清扫路线
              </span>
              <span>
                <i className="vacuum-dot" style={{ background: '#10b981' }} /> 充电座
              </span>
              <span>
                <i className="vacuum-dot" style={{ background: '#8b5cf6' }} /> 机器人
              </span>
              <span>
                <i className="vacuum-dot" style={{ background: '#64748b' }} /> 硬性家具
              </span>
            </div>
          </div>

          <div style={{ display: 'grid', gap: 16 }}>
            <div className="panel">
              <h3>运行状态</h3>
              <div className="vacuum-progress" style={{ marginBottom: 12 }}>
                <div style={{ width: `${progress * 100}%` }} />
              </div>
              <div style={{ display: 'grid', gap: 8 }}>
                {summaryRows.map(([label, value]) => (
                  <div
                    key={label}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      gap: 12,
                      fontSize: 13,
                    }}
                  >
                    <span style={{ color: '#94a3b8' }}>{label}</span>
                    <span>{value}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="panel">
              <h3>清扫说明</h3>
              <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9, fontSize: 13 }}>
                <li>初始位置：充电座跟随户型中扫地机器人的位置，当前位于{state?.livingRoom || '客厅'}。</li>
                <li>覆盖策略：5cm 网格建图，按 25cm 净空膨胀障碍后蛇形清扫。</li>
                <li>避障对象：墙体、门框与所有硬性家具；灯具、插座等非障碍物可穿行，卫生间与屋外不参与清扫。</li>
                <li>路线图：支持导入 JSON 文件（name 与 points: [[x,y],…]，户型坐标系、单位 cm，至少 2 个点），导入后按路线清扫并自动回充。</li>
                <li>低电量或手动回充时自动规划返回充电座。</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

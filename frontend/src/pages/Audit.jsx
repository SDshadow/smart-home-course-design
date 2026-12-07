import React, { useEffect, useState } from 'react';
import { RefreshCw, Search, ShieldCheck } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { auditApi } from '../api/endpoints';

const HOUR_OPTIONS = [
  { value: '1', label: '最近 1 小时' },
  { value: '24', label: '最近 24 小时' },
  { value: '72', label: '最近 3 天' },
  { value: '168', label: '最近 7 天' },
  { value: '720', label: '最近 30 天' },
  { value: '2160', label: '最近 90 天' },
];

const EMPTY_FILTERS = { hours: '24', actor: '', action: '', target: '' };

function formatWhen(value) {
  if (!value) return '--';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '--';
  return `${date.toLocaleDateString('zh-CN')} ${date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })}`;
}

export default function Audit() {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [applied, setApplied] = useState(EMPTY_FILTERS);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [actions, setActions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadLogs = async (active = applied) => {
    setLoading(true);
    try {
      const data = await auditApi.list({
        hours: Number(active.hours) || 24,
        actor: active.actor.trim(),
        action: active.action,
        target: active.target.trim(),
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
      setError('');
    } catch (err) {
      setError(err.detail || '审计日志加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    auditApi
      .actions()
      .then((data) => setActions(data.items || []))
      .catch(() => {});
    loadLogs(EMPTY_FILTERS);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const submit = (event) => {
    event.preventDefault();
    setApplied(filters);
    loadLogs(filters);
  };

  const reset = () => {
    setFilters(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
    loadLogs(EMPTY_FILTERS);
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body" data-testid="audit-page">
        <div className="page-heading">
          <div>
            <h2>审计日志</h2>
            <p>登录、设备命令、场景执行与户型修改等关键操作的可查询记录。</p>
          </div>
          <div className="heading-actions">
            <button className="btn-ghost" onClick={() => loadLogs()}>
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <form className="audit-filters" onSubmit={submit}>
          <label>
            时间范围
            <select
              value={filters.hours}
              onChange={(event) => setFilters({ ...filters, hours: event.target.value })}
              data-testid="audit-hours"
            >
              {HOUR_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            操作者
            <input
              value={filters.actor}
              onChange={(event) => setFilters({ ...filters, actor: event.target.value })}
              placeholder="admin"
              data-testid="audit-actor"
            />
          </label>
          <label>
            动作
            <select
              value={filters.action}
              onChange={(event) => setFilters({ ...filters, action: event.target.value })}
              data-testid="audit-action"
            >
              <option value="">全部动作</option>
              {actions.map((action) => (
                <option key={action} value={action}>
                  {action}
                </option>
              ))}
            </select>
          </label>
          <label>
            目标
            <input
              value={filters.target}
              onChange={(event) => setFilters({ ...filters, target: event.target.value })}
              placeholder="entity:light.light_1"
              data-testid="audit-target"
            />
          </label>
          <div className="audit-filter-actions">
            <button className="btn-primary" type="submit" data-testid="audit-search">
              <Search size={14} /> 查询
            </button>
            <button className="btn-ghost" type="button" onClick={reset}>
              重置
            </button>
          </div>
        </form>

        <div className="audit-summary">
          <span>
            共 <strong>{total}</strong> 条记录
          </span>
          {loading && <span className="muted">加载中…</span>}
        </div>

        <div className="audit-table-wrap">
          <table className="audit-table">
            <thead>
              <tr>
                <th>时间</th>
                <th>操作者</th>
                <th>动作</th>
                <th>目标</th>
                <th>详情</th>
              </tr>
            </thead>
            <tbody>
              {items.map((log) => (
                <tr key={log.id} data-testid={`audit-row-${log.id}`}>
                  <td className="audit-time">{formatWhen(log.ts)}</td>
                  <td>
                    <span className="audit-actor">{log.actor}</span>
                  </td>
                  <td>
                    <span className="audit-action">{log.action}</span>
                  </td>
                  <td>
                    <code>{log.target || '--'}</code>
                  </td>
                  <td>
                    {log.detail && Object.keys(log.detail).length > 0 ? (
                      <details>
                        <summary>查看</summary>
                        <pre>{JSON.stringify(log.detail, null, 2)}</pre>
                      </details>
                    ) : (
                      '--'
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && items.length === 0 && (
            <div className="empty-state">
              <ShieldCheck size={26} /> 当前筛选条件下没有审计记录
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

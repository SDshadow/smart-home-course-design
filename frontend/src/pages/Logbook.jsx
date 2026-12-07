import React, { useEffect, useMemo, useState } from 'react';
import { Bolt, Clapperboard, RefreshCw, ScrollText, Search } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { logbookApi } from '../api/endpoints';
import { formatTime } from '../api/client';

const TYPE_META = {
  entity: { label: '实体', icon: ScrollText, className: 'entity' },
  scene: { label: '场景', icon: Clapperboard, className: 'scene' },
  automation: { label: '自动化', icon: Bolt, className: 'automation' },
};

export default function Logbook() {
  const [items, setItems] = useState([]);
  const [hours, setHours] = useState(24);
  const [type, setType] = useState('all');
  const [query, setQuery] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    try {
      setItems(await logbookApi.list(hours, 300));
      setError('');
    } catch (err) {
      setError(err.detail || '日志加载失败');
    }
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 10000);
    return () => window.clearInterval(timer);
  }, [hours]);

  const filtered = useMemo(() => {
    let list = items;
    if (type !== 'all') list = list.filter((item) => item.type === type);
    if (query.trim()) {
      const needle = query.trim().toLowerCase();
      list = list.filter(
        (item) =>
          item.title.toLowerCase().includes(needle) ||
          (item.message || '').toLowerCase().includes(needle) ||
          (item.entityId || '').toLowerCase().includes(needle),
      );
    }
    return list;
  }, [items, type, query]);

  const grouped = useMemo(() => {
    const map = new Map();
    for (const item of filtered) {
      const date = item.ts ? new Date(item.ts).toLocaleDateString('zh-CN') : '未知日期';
      if (!map.has(date)) map.set(date, []);
      map.get(date).push(item);
    }
    return [...map.entries()];
  }, [filtered]);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>Logbook</h2>
            <p>实体、场景与自动化的统一时间线，按时间倒序聚合。</p>
          </div>
          <div className="heading-actions">
            <select value={hours} onChange={(event) => setHours(Number(event.target.value))}>
              <option value={1}>最近 1 小时</option>
              <option value={6}>最近 6 小时</option>
              <option value={24}>最近 24 小时</option>
              <option value={168}>最近 7 天</option>
            </select>
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="toolbar">
          <label className="search-box">
            <Search size={15} />
            <input
              placeholder="搜索实体、设备或事件"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <select value={type} onChange={(event) => setType(event.target.value)}>
            <option value="all">全部事件</option>
            <option value="entity">实体</option>
            <option value="scene">场景</option>
            <option value="automation">自动化</option>
          </select>
        </div>

        {grouped.length === 0 && <div className="empty-state">没有匹配的日志</div>}

        {grouped.map(([date, list]) => (
          <section key={date} className="logbook-day">
            <h3 className="room-title">
              {date}
              <span>{list.length} 条事件</span>
            </h3>
            <div className="logbook-list">
              {list.map((item, index) => {
                const meta = TYPE_META[item.type] || TYPE_META.entity;
                const Icon = meta.icon;
                return (
                  <div key={`${item.ts}-${index}`} className={`logbook-item ${meta.className}`}>
                    <span className="logbook-icon">
                      <Icon size={15} />
                    </span>
                    <div className="logbook-main">
                      <div className="logbook-head">
                        <strong>{item.title}</strong>
                        <span className="logbook-time">{formatTime(item.ts)}</span>
                      </div>
                      <div className="logbook-message">
                        {item.message}
                        {item.deviceName && <span> · {item.deviceName}</span>}
                        {item.entityId && <code>{item.entityId}</code>}
                      </div>
                    </div>
                    <span className={`logbook-type ${meta.className}`}>{meta.label}</span>
                  </div>
                );
              })}
            </div>
          </section>
        ))}
      </main>
    </div>
  );
}

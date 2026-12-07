import React, { useEffect, useState } from 'react';
import { Bell, CheckCheck, RefreshCw } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { notificationApi } from '../api/endpoints';
import { useDeviceStore } from '../store/useDeviceStore';

function formatWhen(value) {
  if (!value) return '--';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '--';
  return `${date.toLocaleDateString('zh-CN')} ${date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  })}`;
}

export default function Notifications() {
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [filter, setFilter] = useState('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const setUnreadNotifications = useDeviceStore((state) => state.setUnreadNotifications);

  const load = async () => {
    setLoading(true);
    try {
      const data = await notificationApi.list(100, filter === 'unread');
      setItems(data.items || []);
      setUnread(data.unread || 0);
      setUnreadNotifications(data.unread || 0);
      setError('');
    } catch (err) {
      setError(err.detail || '通知加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  const markRead = async (notification) => {
    if (notification.read) return;
    try {
      const updated = await notificationApi.markRead(notification.id);
      setItems((previous) =>
        previous.map((item) => (item.id === updated.id ? updated : item)),
      );
      const next = Math.max(0, unread - 1);
      setUnread(next);
      setUnreadNotifications(next);
    } catch (err) {
      setError(err.detail || '标记已读失败');
    }
  };

  const markAllRead = async () => {
    try {
      await notificationApi.markAllRead();
      setItems((previous) =>
        previous.map((item) => ({
          ...item,
          read: true,
          readAt: item.readAt || new Date().toISOString(),
        })),
      );
      setUnread(0);
      setUnreadNotifications(0);
    } catch (err) {
      setError(err.detail || '全部标记已读失败');
    }
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body" data-testid="notification-center">
        <div className="page-heading">
          <div>
            <h2>通知中心</h2>
            <p>
              自动化通知会持久化到这里。
              {unread > 0 ? ` 当前 ${unread} 条未读。` : ' 没有未读通知。'}
            </p>
          </div>
          <div className="heading-actions">
            <button className="btn-ghost" onClick={load}>
              <RefreshCw size={14} /> 刷新
            </button>
            <button
              className="btn-primary"
              onClick={markAllRead}
              disabled={unread === 0}
              data-testid="mark-all-read"
            >
              <CheckCheck size={14} /> 全部已读
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="notification-filter">
          <button
            className={`btn-ghost ${filter === 'all' ? 'active' : ''}`}
            onClick={() => setFilter('all')}
          >
            全部
          </button>
          <button
            className={`btn-ghost ${filter === 'unread' ? 'active' : ''}`}
            onClick={() => setFilter('unread')}
            data-testid="filter-unread"
          >
            未读 {unread > 0 ? `(${unread})` : ''}
          </button>
          {loading && <span className="muted">加载中…</span>}
        </div>

        <div className="notification-list">
          {items.map((notification) => (
            <article
              key={notification.id}
              className={`notification-card ${notification.read ? '' : 'unread'}`}
              onClick={() => markRead(notification)}
              data-testid={`notification-${notification.id}`}
            >
              <span className="notification-card-icon">
                <Bell size={16} />
              </span>
              <div className="notification-card-body">
                <header>
                  <h3>{notification.title || '通知'}</h3>
                  {!notification.read && <span className="notification-unread-dot" />}
                </header>
                <p>{notification.message}</p>
                <footer>
                  <span>{formatWhen(notification.createdAt)}</span>
                  <span>{notification.source || 'system'}</span>
                  {notification.read ? (
                    <span className="notification-read-label">已读</span>
                  ) : (
                    <button
                      type="button"
                      className="btn-ghost"
                      onClick={(event) => {
                        event.stopPropagation();
                        markRead(notification);
                      }}
                      data-testid={`mark-read-${notification.id}`}
                    >
                      标记已读
                    </button>
                  )}
                </footer>
              </div>
            </article>
          ))}
          {!loading && items.length === 0 && (
            <div className="empty-state">
              <Bell size={26} /> {filter === 'unread' ? '没有未读通知' : '还没有通知'}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

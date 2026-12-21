import React, { useEffect, useRef, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { LogOut, MoreHorizontal, Wifi, WifiOff } from 'lucide-react';

import { APP_LINKS, MORE_LINKS } from '../../constants/navigation';
import { useAuthStore } from '../../store/useAuthStore';
import { useDeviceStore } from '../../store/useDeviceStore';
import { roleLabel, can } from '../../utils/permissions';
import { LensIconButton } from '../lens/LensComponents';

export default function AppNav() {
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const connected = useDeviceStore((state) => state.connected);
  const unread = useDeviceStore((state) => state.unreadNotifications);
  const navigate = useNavigate();
  const location = useLocation();
  const [moreOpen, setMoreOpen] = useState(false);
  const moreRef = useRef(null);

  useEffect(() => {
    setMoreOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onPointerDown = (event) => {
      if (moreRef.current && !moreRef.current.contains(event.target)) {
        setMoreOpen(false);
      }
    };
    const onKeyDown = (event) => {
      if (event.key === 'Escape') setMoreOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [moreOpen]);

  const moreLinks = MORE_LINKS.filter(
    (link) => !link.adminOnly || can(user, 'admin'),
  );

  return (
    <header className="app-nav">
      <NavLink to="/view3d" className="app-nav-brand">
        <span className="app-nav-logo">智</span>
        <span>
          智居管家
          <small>智能家居控制台</small>
        </span>
      </NavLink>

      <nav className="app-nav-links lg-dock">
        {APP_LINKS.map(({ to, label, icon: Icon, newTab }) =>
          newTab ? (
            <a
              key={to}
              href={to}
              target="_blank"
              rel="noopener noreferrer"
              className="app-nav-link"
            >
              {React.createElement(Icon, { size: 15 })}
              {label}
            </a>
          ) : (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `app-nav-link ${isActive ? 'active' : ''}`}
            >
              {React.createElement(Icon, { size: 15 })}
              {label}
            </NavLink>
          ),
        )}
      </nav>

      <div className="app-nav-right">
        <span className={`ws-pill ${connected ? 'on' : 'off'}`}>
          {connected ? <Wifi size={13} /> : <WifiOff size={13} />}
          {connected ? '实时连接' : '连接中'}
        </span>
        <span className={`app-nav-user role-${user?.role || 'guest'}`}>
          <span className="role-badge" data-testid="role-badge">
            {roleLabel(user?.role)}
          </span>
          {user?.display_name || user?.username || '访客'}
        </span>
        <div className="app-nav-more-wrap" ref={moreRef}>
          <LensIconButton
            className={`app-nav-more lg-surface ${moreOpen ? 'open' : ''}`}
            onClick={() => setMoreOpen((value) => !value)}
            aria-haspopup="menu"
            aria-expanded={moreOpen}
            aria-label="更多页面"
            title="更多"
            data-testid="nav-more"
          >
            <MoreHorizontal size={16} />
            {unread > 0 && (
              <span className="nav-badge" data-testid="notification-badge">
                {unread > 99 ? '99+' : unread}
              </span>
            )}
          </LensIconButton>
          {moreOpen && (
            <div className="nav-more-menu" role="navigation" data-testid="nav-more-menu">
              {moreLinks.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  className="nav-more-item"
                  onClick={() => setMoreOpen(false)}
                >
                  {React.createElement(Icon, { size: 15 })}
                  <span>{label}</span>
                  {to === '/notifications' && unread > 0 && (
                    <span className="nav-more-count">{unread > 99 ? '99+' : unread}</span>
                  )}
                </NavLink>
              ))}
            </div>
          )}
        </div>
        <button
          className="btn-icon"
          title="退出登录"
          onClick={() => {
            logout();
            navigate('/login');
          }}
        >
          <LogOut size={15} />
        </button>
      </div>
    </header>
  );
}
